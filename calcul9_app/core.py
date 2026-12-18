from __future__ import annotations

import email
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from email import policy
from email.utils import parseaddr
from html import unescape
from pathlib import Path
from typing import Any


DATA_DIR = Path(os.getenv("CALCUL9_DATA_DIR", "data"))


@dataclass
class Attachment:
    filename: str
    text: str
    warning: str | None = None


@dataclass
class ParsedMail:
    message_id: str
    sender: str
    subject: str
    body: str
    attachments: list[Attachment] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n".join([self.subject, self.body, *(a.text for a in self.attachments)])


def _plain_html(value: str) -> str:
    value = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1>", "", value)
    value = re.sub(r"(?i)<(?:br|/p|/div)\b[^>]*>", "\n", value)
    return unescape(re.sub(r"<[^>]+>", "", value)).strip()


def _tesseract(image: bytes) -> str:
    executable = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    if not executable:
        raise RuntimeError("Tesseract is unavailable; install it or set TESSERACT_CMD")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "image.png"
        path.write_bytes(image)
        result = subprocess.run([executable, str(path), "stdout"], capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "Tesseract failed")
        return result.stdout.strip()


def extract_attachment(filename: str, payload: bytes) -> Attachment:
    suffix = Path(filename).suffix.lower()
    try:
        if suffix == ".pdf":
            import pymupdf as fitz

            with fitz.open(stream=payload, filetype="pdf") as document:
                pages = []
                for page in document:
                    text = page.get_text().strip()
                    if not text:
                        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                        text = _tesseract(pix.tobytes("png"))
                    pages.append(text)
                return Attachment(filename, "\n".join(pages).strip())
        if suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}:
            return Attachment(filename, _tesseract(payload))
        return Attachment(filename, "", "Unsupported attachment type")
    except (ImportError, OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        return Attachment(filename, "", str(exc))


def parse_eml(raw: bytes, message_id: str | None = None) -> ParsedMail:
    message = email.message_from_bytes(raw, policy=policy.default)
    plain = []
    html = []
    attachments = []
    for part in message.walk():
        if part.is_multipart():
            continue
        filename = part.get_filename()
        if filename:
            attachments.append(extract_attachment(filename, part.get_payload(decode=True) or b""))
        elif part.get_content_type() == "text/plain":
            plain.append(part.get_content())
        elif part.get_content_type() == "text/html":
            html.append(_plain_html(part.get_content()))
    return ParsedMail(
        message_id=message_id or str(message.get("Message-ID") or "").strip("<>"),
        sender=str(message.get("From") or ""),
        subject=str(message.get("Subject") or ""),
        body="\n".join(plain or html).strip(),
        attachments=attachments,
    )


def detect_intent(text: str) -> tuple[str, dict[str, Any]]:
    """Small, predictable parser for the supported example commands."""
    normalized = " ".join(text.split())
    if re.search(r"\b(?:create|record|add)\s+(?:a\s+)?bill\b|\binvoice\s*(?:number|no\.?|#)\s*[:#]", text, re.I):
        vendor = re.search(r"(?im)^\s*(?:vendor|supplier)\s*:\s*(.+?)\s*$", text)
        invoice = re.search(r"(?im)^\s*(?:invoice\s*(?:number|no\.?|#)|invoice id)\s*[:#]?\s*(.+?)\s*$", text)
        total = re.search(r"(?im)^\s*(?:total|amount due)\s*:\s*\$?\s*([\d,]+(?:\.\d{1,2})?)\s*$", text)
        if vendor and invoice and total:
            return "create_bill", {
                "vendor": vendor.group(1).strip(),
                "invoice_number": invoice.group(1).strip(),
                "amount": float(total.group(1).replace(",", "")),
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


class LocalLedger:
    def __init__(self, path: Path | None = None):
        self.path = path or DATA_DIR / "ledger.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {
            "vendors": [{"id": "v1", "name": "Acme Supplies"}],
            "accounts": [{"id": "a1", "name": "Checking", "balance": 1000.0}],
            "bills": [],
            "processed": {},
        }

    def save(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False) as temp:
            json.dump(self.data, temp, indent=2)
            temporary_path = Path(temp.name)
        temporary_path.replace(self.path)

    def execute(self, intent: str, args: dict[str, Any]) -> Any:
        if intent == "list_vendors":
            return self.data["vendors"]
        if intent == "list_accounts":
            return self.data["accounts"]
        if intent == "list_bills":
            return self.data["bills"]
        if intent == "add_vendor":
            name = args["name"]
            existing = next((v for v in self.data["vendors"] if v["name"].casefold() == name.casefold()), None)
            if existing:
                return existing
            vendor = {"id": f"v{len(self.data['vendors']) + 1}", "name": name}
            self.data["vendors"].append(vendor)
            self.save()
            return vendor
        if intent == "create_bill":
            existing = next((b for b in self.data["bills"] if b["invoice_number"] == args["invoice_number"] and b["vendor"].casefold() == args["vendor"].casefold()), None)
            if existing:
                return existing
            bill = {"id": f"b{len(self.data['bills']) + 1}", **args}
            self.data["bills"].append(bill)
            self.save()
            return bill
        raise ValueError(f"Unsupported intent: {intent}")


def process_mail(raw: bytes, ledger: LocalLedger | None = None, message_id: str | None = None, provider=None, allowed_senders: set[str] | None = None) -> dict[str, Any]:
    ledger = ledger or LocalLedger()
    mail = parse_eml(raw, message_id)
    if not mail.message_id:
        mail.message_id = hashlib.sha256(raw).hexdigest()
    scope = "qbo" if provider else "local"
    key = f"{scope}:{mail.message_id}"
    if key in ledger.data["processed"]:
        return ledger.data["processed"][key]
    intent, args = detect_intent(mail.full_text)
    warning = any(a.warning for a in mail.attachments)
    sender = parseaddr(mail.sender)[1].casefold()
    untrusted = allowed_senders is not None and sender not in allowed_senders
    unsupported = provider is not None and intent == "create_bill"
    status = "needs_review" if intent == "unrecognized" or warning or untrusted or unsupported else "processed"
    result = {
        "message": asdict(mail),
        "intent": intent,
        "data": (provider or ledger).execute(intent, args) if status == "processed" else None,
        "status": status,
    }
    if result["status"] == "processed":
        ledger.data["processed"][key] = result
        ledger.save()
    return result
