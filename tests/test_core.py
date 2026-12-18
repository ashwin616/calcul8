import tempfile
import unittest
import os
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

from calcul9_app import load_env
from calcul9_app.core import LocalLedger, detect_intent, process_mail


class CoreTests(unittest.TestCase):
    def test_multiple_invoice_pdfs_remain_separate(self):
        try:
            import pymupdf
        except ImportError:
            self.skipTest("PyMuPDF is optional")
        message = EmailMessage()
        message.set_content("Two invoices attached.")
        for number in (1, 2):
            with pymupdf.open() as pdf:
                page = pdf.new_page()
                page.insert_text((72, 72), f"Vendor: Supplier {number}\nInvoice Number: INV-{number}\nTotal: {number}.00")
                message.add_attachment(pdf.tobytes(), maintype="application", subtype="pdf", filename=f"{number}.pdf")
        with tempfile.TemporaryDirectory() as folder:
            ledger = LocalLedger(Path(folder) / "ledger.json")
            result = process_mail(message.as_bytes(), ledger)
            self.assertEqual(result["status"], "processed")
            self.assertEqual([(b["vendor"], b["amount"]) for b in result["data"]], [("Supplier 1", 1), ("Supplier 2", 2)])

    def test_demo_and_duplicate(self):
        with tempfile.TemporaryDirectory() as folder:
            ledger = LocalLedger(Path(folder) / "ledger.json")
            raw = Path("examples/add_vendor.eml").read_bytes()
            first = process_mail(raw, ledger)
            second = process_mail(raw, ledger)
            self.assertEqual(first["status"], "processed")
            self.assertEqual(first, second)
            self.assertEqual(len(ledger.data["vendors"]), 2)

    def test_unsupported_attachment_requires_review(self):
        raw = b"From: a@example.com\nSubject: Add vendor: Test Vendor\nMessage-ID: <warning@example.com>\nMIME-Version: 1.0\nContent-Type: multipart/mixed; boundary=xyz\n\n--xyz\nContent-Type: text/plain\n\nAdd vendor: Test Vendor\n--xyz\nContent-Type: application/octet-stream\nContent-Disposition: attachment; filename=unknown.bin\n\nabc\n--xyz--\n"
        with tempfile.TemporaryDirectory() as folder:
            ledger = LocalLedger(Path(folder) / "ledger.json")
            result = process_mail(raw, ledger)
            self.assertEqual(result["status"], "needs_review")
            self.assertEqual(len(ledger.data["vendors"]), 1)

    def test_supported_commands(self):
        self.assertEqual(detect_intent("List all vendors")[0], "list_vendors")
        self.assertEqual(detect_intent("show accounts")[0], "list_accounts")
        self.assertEqual(detect_intent("list bills")[0], "list_bills")
        self.assertEqual(detect_intent("hello")[0], "unrecognized")

    def test_env_loads_without_overriding_process_environment(self):
        with tempfile.TemporaryDirectory() as folder:
            env_file = Path(folder) / ".env"
            env_file.write_text("TEST_CALCUL9_KEY=from-file\n", encoding="utf-8")
            with patch.dict(os.environ, {"TEST_CALCUL9_KEY": "from-process"}):
                load_env(env_file)
                self.assertEqual(os.environ["TEST_CALCUL9_KEY"], "from-process")
            with patch.dict(os.environ, {}, clear=True):
                load_env(env_file)
                self.assertEqual(os.environ["TEST_CALCUL9_KEY"], "from-file")

    def test_invoice_creates_one_bill_and_untrusted_sender_does_not(self):
        with tempfile.TemporaryDirectory() as folder:
            ledger = LocalLedger(Path(folder) / "ledger.json")
            raw = Path("examples/invoice.eml").read_bytes()
            blocked = process_mail(raw, ledger, allowed_senders={"other@example.com"})
            self.assertEqual(blocked["status"], "needs_review")
            self.assertEqual(ledger.data["bills"], [])
            result = process_mail(raw, ledger, allowed_senders={"billing@example.com"})
            self.assertEqual(result["intent"], "create_bill")
            self.assertEqual(result["data"]["amount"], 125.5)
            process_mail(raw, ledger)
            self.assertEqual(len(ledger.data["bills"]), 1)

    def test_invoice_text_from_pdf_attachment(self):
        try:
            import pymupdf as fitz
        except ImportError:
            self.skipTest("PyMuPDF is optional")
        document = fitz.open()
        page = document.new_page()
        page.insert_text((72, 72), "Vendor: Paper Works\nInvoice Number: PDF-7\nTotal: $42.00")
        pdf = document.tobytes()
        document.close()
        message = EmailMessage()
        message["From"] = "billing@example.com"
        message["Subject"] = "Invoice attached"
        message["Message-ID"] = "<pdf-test@example.com>"
        message.set_content("Please process the attached invoice.")
        message.add_attachment(pdf, maintype="application", subtype="pdf", filename="invoice.pdf")
        with tempfile.TemporaryDirectory() as folder:
            result = process_mail(message.as_bytes(), LocalLedger(Path(folder) / "ledger.json"))
            self.assertEqual(result["intent"], "create_bill")
            self.assertEqual(result["data"]["amount"], 42.0)


if __name__ == "__main__":
    unittest.main()
