import email
import hashlib
import os
import re
from dataclasses import asdict
from email import policy
from email.utils import parseaddr
from typing import Any

from .email_agent import parse_eml
from .ledger import LocalLedger
from .amounts import invoice_total


def detect_intent(text: str) -> tuple[str, dict[str, Any]]:
    """Small, predictable parser for the supported example commands."""
    text = "\n".join(text.splitlines())
    normalized = " ".join(text.split())
    if re.search(r"\b(?:create|record|add)\s+(?:a\s+)?bill\b|\binvoice\s*(?:number|no\.?|#)\s*[:#]", text, re.I):
        vendors = set(re.findall(r"(?im)^[ \t]*(?:vendor|supplier)[ \t]*:[ \t]*([^\s\r\n][^\r\n]*)$", text))
        invoices = set(re.findall(r"(?im)^[ \t]*invoice[ \t]*(?:number|no\.?|#|id)[ \t]*[:#]?[ \t]*([^\s:#][^\r\n]*)$", text))
        total = invoice_total(text)
        if len(vendors) == len(invoices) == 1 and total:
            return "create_bill", {
                "vendor": vendors.pop().strip(),
                "invoice_number": invoices.pop().strip(),
                "amount": float(total),
            }
        return "unrecognized", {}
    vendor = re.search(r"(?:add|create) vendor\s*[:\-]?\s*([^\n,.]+)", text, re.I)
    if vendor:
        return "add_vendor", {"name": vendor.group(1).strip()}
    if re.search(r"\b(?:list|show|all)\b.*\bvendors?\b", normalized, re.I):
        return "list_vendors", {}
    if re.search(r"\b(?:list|show|all)\b.*\b(?:accounts?|chart of accounts)\b", normalized, re.I):
        return "list_accounts", {}
    if re.search(r"\b(?:list|show|all)\b.*\bbills?\b", normalized, re.I):
        return "list_bills", {}
    return "unrecognized", {}


def attachment_action(attachment):
    if attachment.warning or not attachment.text.strip():
        attachment.warning = attachment.warning or "No readable text"
        return None
    intent, args = detect_intent(attachment.text)
    if intent == "create_bill":
        return args
    if os.getenv("GROQ_API_KEY"):
        from .groq_invoice import extract_fields
        try:
            return extract_fields(attachment.text)
        except RuntimeError as exc:
            attachment.warning = str(exc)
        except (OSError, ValueError, KeyError, IndexError) as exc:
            attachment.warning = f"Groq field extraction failed: {type(exc).__name__}"
    return None


def requested_lists(text):
    """Recognize compound read requests such as 'list vendors and accounts'."""
    actions = []
    for clause in re.split(r"[.;\n]", text.casefold()):
        match = re.search(r"\b(?:list|show)(?: me)?(?: all)?(?: the)? (.+)", clause)
        if not match:
            continue
        for item in re.split(r",|\band\b", match[1]):
            resource = re.fullmatch(r"\s*(?:(?:show|list)\s+)?(?:all\s+)?(vendors|accounts|bills)\s*", item)
            if resource:
                action = "list_" + resource[1]
                if action not in actions:
                    actions.append(action)
    return actions


def process_mail(raw: bytes, ledger: LocalLedger | None = None, message_id: str | None = None, provider=None, allowed_senders: set[str] | None = None) -> dict[str, Any]:
    ledger = ledger or LocalLedger()
    header = email.message_from_bytes(raw, policy=policy.default)
    identity = message_id or str(header.get("Message-ID") or "").strip("<>") or hashlib.sha256(raw).hexdigest()
    cache_key = f"{'qbo' if provider else 'local'}:{identity}"
    sender = parseaddr(str(header.get("From") or ""))[1].casefold()
    if allowed_senders is not None and sender not in allowed_senders:
        return {"message": {"message_id": identity, "sender": sender, "attachments": []},
                "intent": "unrecognized", "data": None, "status": "needs_review"}
    if cache_key in ledger.data["processed"]:
        return ledger.data["processed"][cache_key]
    mail = parse_eml(raw, identity)
    intent, args = detect_intent(mail.full_text)
    batch = []
    lists = requested_lists(mail.full_text) if not mail.attachments and intent.startswith("list_") else []
    if len(lists) > 1:
        intent = "list_multiple"
    if len(mail.attachments) > 1:
        intent = "create_bills"
        for attachment in mail.attachments:
            fields = attachment_action(attachment)
            if fields is None:
                attachment.warning = attachment.warning or "Invoice fields require review"
            else:
                batch.append(fields)
    elif mail.attachments:
        intent, args = "unrecognized", {}
        fields = attachment_action(mail.attachments[0])
        if fields:
            intent, args = "create_bill", fields
    warning = any(a.warning for a in mail.attachments)
    status = "needs_review" if intent == "unrecognized" or warning else "processed"
    data = None
    if status == "processed":
        target = provider or ledger
        if intent == "list_multiple":
            data = [{"intent": action, "data": target.execute(action, {})} for action in lists]
        elif batch:
            data = [target.execute("create_bill", fields) for fields in batch]
        else:
            data = target.execute(intent, args)
    result = {
        "message": asdict(mail),
        "intent": intent,
        "data": data,
        "status": status,
    }
    if result["status"] == "processed":
        ledger.data["processed"][cache_key] = result
        ledger.save()
    return result
