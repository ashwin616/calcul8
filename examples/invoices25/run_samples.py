"""From the repository root: python -m examples.invoices25.run_samples"""
import csv
import tempfile
import re
import time
from decimal import Decimal
from email.message import EmailMessage
from pathlib import Path

from calcul9_app.core import LocalLedger, process_mail


def main():
    folder = Path(__file__).resolve().parent
    with (folder / "expected.csv").open() as stream:
        samples = list(csv.DictReader(stream))
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        ledger = LocalLedger(Path(tmp) / "ledger.json")
        for sample in samples:
            file = folder / sample["file"]
            msg = EmailMessage()
            msg.set_content("Please process the attached invoice.")
            mime = ("application", "pdf") if file.suffix == ".pdf" else ("image", "png")
            msg.add_attachment(file.read_bytes(), maintype=mime[0], subtype=mime[1], filename=file.name)
            raw = msg.as_bytes()
            for attempt in range(4):
                result = process_mail(raw, ledger)
                warning = result["message"]["attachments"][0]["warning"] or ""
                retry = re.fullmatch(r"Groq rate limit; retry after ([0-9.]+) seconds", warning)
                if not retry or attempt == 3 or float(retry[1]) > 120:
                    break
                time.sleep(1 + float(retry[1]))
            bill = result.get("data") or {}
            matched = (result["status"] == "processed"
                       and bill.get("vendor") == sample["vendor"]
                       and bill.get("invoice_number") == sample["invoice_number"]
                       and Decimal(str(bill.get("amount", 0))) == Decimal(sample["amount_usd"]))
            item = result["message"]["attachments"][0]
            results.append([file.name, "pass" if matched else "fail", result["status"], bill.get("vendor"),
                            bill.get("invoice_number"), bill.get("amount"), item["warning"]])
            print(file.name, results[-1][1], flush=True)
    with (folder / "results.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["file", "check", "status", "actual_vendor", "actual_number", "actual_amount", "warning"])
        writer.writerows(results)
    return int(any(row[1] != "pass" for row in results))


if __name__ == "__main__":
    raise SystemExit(main())
