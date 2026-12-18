"""Recognize explicit USD totals supported by the demo ledger."""
import re
from decimal import Decimal


LABEL = r"(?:grand total|invoice total|total(?: amount)?|balance due|amount due)"


def invoice_total(text):
    totals = set()
    for line in text.splitlines():
        line = line.strip()
        if not re.match(LABEL + r"\b", line, re.I):
            continue
        match = re.fullmatch(
            LABEL + r"\s*:?\s*(?:USD\s*)?\$?\s*((?:\d{1,3}(?:,\d{3})+|\d{1,12})(?:\.\d{1,2})?)(?:\s+USD)?",
            line, re.I,
        )
        if not match:
            return None
        totals.add(Decimal(match[1].replace(",", "")))
    if len(totals) == 1:
        amount = totals.pop()
        if 0 < amount < 10**12:
            return amount
    return None
