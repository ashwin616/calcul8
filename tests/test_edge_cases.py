import json
import os
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import Mock, patch

import pymupdf
import requests

from calcul9_app.core import LocalLedger, detect_intent, process_mail
from calcul9_app.email_agent import extract_attachment
from calcul9_app.gmail import poll_gmail, process_gmail_once
from calcul9_app.groq_invoice import extract_fields
from calcul9_app.qbo import QuickBooksLedger


def invoice(number, total="123.45"):
    return f"Vendor: Demo Supplies\nInvoice Number: D-{number}\nTotal: {total}"


def pdf(text, scanned=False):
    with pymupdf.open() as doc:
        if scanned:
            doc.new_page()
        doc.new_page().insert_text((30, 50), text)
        return doc.tobytes()


class EdgeCases(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ledger = LocalLedger(Path(folder.name) / "ledger.json")
        env = patch.dict(os.environ, GROQ_API_KEY="")
        env.start()
        self.addCleanup(env.stop)

    def message(self, attachments, body="See attached"):
        msg = EmailMessage()
        msg["From"] = "demo@example.com"
        msg["To"] = "receiver@example.com"
        msg["Cc"] = "team@example.com"
        msg.set_content(body)
        for name, content in attachments:
            msg.add_attachment(content, maintype="application", subtype="octet-stream", filename=name)
        return msg.as_bytes()

    def test_amount_and_missing_field_boundaries(self):
        for value in ("0", "-12", "(12)", "2,5", "1,,2", ",", "EUR 12", "1.123", "12\nAmount Due: 10"):
            with self.subTest(value=value):
                self.assertEqual(detect_intent(invoice(1, value))[0], "unrecognized")
        for field in ("Vendor: Demo Supplies", "Invoice Number: D-1"):
            with self.subTest(field=field):
                self.assertEqual(detect_intent(invoice(1).replace(field, field.split(":")[0]+":"))[0], "unrecognized")
        self.assertEqual(detect_intent(invoice(1, "$1,234.56").replace("\n", "\r\n"))[1]["amount"], 1234.56)

    def test_batch_matrix_and_delivery_replay(self):
        for pdfs, images in [(1, 0), (1, 1), (0, 2), (5, 0), (5, 5)]:
            with self.subTest(pdfs=pdfs, images=images):
                files = [(f"{i}.pdf", pdf(invoice(i))) for i in range(pdfs)]
                files += [(f"{i}.jpg", invoice(i+pdfs).encode()) for i in range(images)]
                with patch("calcul9_app.email_agent._ocr", side_effect=lambda b:b.decode()):
                    raw = self.message(files)
                    first = process_mail(raw, self.ledger)
                    self.assertEqual(first["status"], "processed")
                    self.assertEqual(process_mail(raw, self.ledger), first)
                    bills = first["data"] if isinstance(first["data"], list) else [first["data"]]
                    self.assertEqual(len({b["invoice_number"] for b in bills}), pdfs+images)

    def test_multipage_scanned_and_text_pdfs(self):
        with patch("calcul9_app.email_agent._ocr", return_value="Cover sheet") as ocr:
            raw = self.message([(f"{i}.pdf", pdf(invoice(i), scanned=True)) for i in range(5)])
            self.assertEqual(len(process_mail(raw, self.ledger)["data"]), 5)
            self.assertEqual(ocr.call_count, 5)

    def test_invalid_and_mixed_files_make_no_writes(self):
        for bad in [("broken.pdf", b"bad"), ("empty.png", b""), ("spreadsheet.csv", b"foo")]:
            with self.subTest(bad=bad[0]):
                result = process_mail(self.message([("valid.pdf", pdf(invoice(1))), bad]), self.ledger)
                self.assertEqual(result["status"], "needs_review")
                self.assertEqual(self.ledger.data["bills"], [])

    def test_attachment_overrides_conflicting_body(self):
        msg = self.message([("invoice.pdf", pdf(invoice(7)))], invoice(8, "999"))
        self.assertEqual(process_mail(msg, self.ledger)["data"]["invoice_number"], "D-7")

    def test_quoted_and_unknown_charset(self):
        raw = b"Content-Type: text/plain; charset=unknown123\n\nHello\nOn Monday, Bob wrote:\nAdd vendor: Unwanted"
        self.assertEqual(process_mail(raw, self.ledger)["status"], "needs_review")

    def test_groq_incomplete_or_malformed_response(self):
        for reply in [{}, {"choices":[]}, {"choices":[{"finish_reason":"length","message":{"content":"cut"}}]}]:
            with self.subTest(reply=reply), patch.dict(os.environ, GROQ_API_KEY="test"), patch("requests.post") as post:
                post.return_value.json.return_value = reply
                with self.assertRaises(ValueError):
                    extract_fields(invoice(1))

    def test_groq_amount_requires_complete_unambiguous_evidence(self):
        for line in ("Subtotal: 12", "Total: -12", "Total: EUR 12", "Total: 12\nAmount Due: 11"):
            with self.subTest(line=line):
                fields = {"vendor":"Vendor A", "invoice_number":"Demo-1", "amount":"12", "total_line":line.splitlines()[0]}
                with patch("calcul9_app.groq_invoice._complete", return_value=json.dumps(fields)):
                    self.assertIsNone(extract_fields("Vendor A\nDemo-1\n"+line))

    def test_ocr_timeout_is_reviewable(self):
        with patch("calcul9_app.email_agent._ocr", side_effect=requests.Timeout("OCR timed out")):
            self.assertTrue(extract_attachment("demo.png", b"demo").warning)

    def test_empty_mailbox(self):
        service = Mock()
        service.users.return_value.messages.return_value.list.return_value.execute.return_value = {}
        self.assertEqual(process_gmail_once(ledger=self.ledger, service=service), [])

    def test_poll_recovers_after_network_outage(self):
        service = Mock()
        listing = service.users.return_value.messages.return_value.list.return_value.execute
        listing.side_effect = [TimeoutError(), {"messages":[{"id":"m"}]}]
        with patch("calcul9_app.gmail.gmail_service", return_value=service), patch("calcul9_app.gmail.LocalLedger", return_value=self.ledger), patch("calcul9_app.gmail.time.sleep") as sleep, patch("calcul9_app.gmail._process_page", return_value=[{"status":"processed"}]), self.assertLogs(level="WARNING"):
            stream = poll_gmail("is:unread", 10, 30, None)
            self.assertEqual(next(stream)["status"], "processed")
            stream.close()
            sleep.assert_called_once_with(30)

    def test_partial_batch_retry_reuses_completed_bill(self):
        raw = self.message([(f"{i}.pdf", pdf(invoice(i))) for i in (1,2)])
        execute = self.ledger.execute
        def interrupt_second(intent, args):
            if args["invoice_number"] == "D-2":
                raise TimeoutError()
            return execute(intent, args)
        with patch.object(self.ledger, "execute", side_effect=interrupt_second), self.assertRaises(TimeoutError):
            process_mail(raw, self.ledger)
        restarted = LocalLedger(self.ledger.path)
        self.assertEqual(process_mail(raw, restarted)["status"], "processed")
        self.assertEqual(len(restarted.data["bills"]), 2)

    def test_quickbooks_refresh_once_then_propagate(self):
        with patch.dict(os.environ, QB_REALM_ID="test", QB_ACCESS_TOKEN="test"):
            provider = QuickBooksLedger()
        denied = Mock(status_code=401)
        denied.raise_for_status.side_effect = requests.HTTPError()
        with patch.object(provider,"_send",return_value=denied) as send, patch.object(provider,"_refresh") as refresh:
            with self.assertRaises(requests.HTTPError):
                provider._request("GET", "query")
            refresh.assert_called_once()
            self.assertEqual(send.call_count, 2)
