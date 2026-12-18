# Calcul9

Calcul9 turns an emailed supplier invoice into a QuickBooks sandbox bill. It reads the attachment, extracts the vendor, invoice number and total, and checks those fields before posting. You can try the same workflow offline with a sample email and a local JSON ledger.

## Run locally

From the repository root on Windows, use Python 3.10 or newer:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-gmail.txt
.\.venv\Scripts\python.exe -m calcul9_app process examples/invoice.eml
```

The sample returns `processed` and creates bill **INV-1001** for **Blue Sky Supplies**, **$125.50**, in `data/ledger.json`. This example needs no credentials. The ledger also supports adding vendors and listing vendors, accounts and bills. Run one process at a time against the local ledger.

## Connect the demo services

Create a private `.env` from the [configuration template](.env.example) on first setup. This PowerShell command preserves an existing configuration:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

| Service | Setup |
| --- | --- |
| Gmail | Enable the Gmail API and create a Desktop OAuth client. For a personal account in testing mode, add the receiving Gmail address as a test user. Set `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET` and `CALCUL9_ALLOWED_SENDERS` in `.env`. The last field lists **sender** addresses separated by commas. For a self-email demo, use your own address. [Google setup guide](https://developers.google.com/workspace/gmail/api/quickstart/python) |
| Groq | Set `GROQ_API_KEY` for image and scanned PDF transcription with `qwen/qwen3.8-27b`. Calcul9 also uses Groq to extract fields from unfamiliar attachment layouts. With this enabled, the relevant image or extracted text is sent to Groq. Text PDFs with recognized fields are processed locally by PyMuPDF. For local OCR without a Groq key, install Tesseract and put it on PATH or set `TESSERACT_CMD`. [Groq vision guide](https://console.groq.com/docs/vision) |
| QuickBooks | Authorize a sandbox company in the Intuit OAuth Playground with the Accounting scope. Set `QB_REALM_ID` and `QB_ACCESS_TOKEN`. For renewal, enter the same development app's `QB_CLIENT_ID`, `QB_CLIENT_SECRET` and the latest `QB_REFRESH_TOKEN`. After an authorization failure (HTTP 401), Calcul9 refreshes once, saves both new tokens to the private `.env`, and retries. [Intuit OAuth Playground](https://developer.intuit.com/app/developer/playground) |

## Run the interview demo

1. Email yourself the [sample PDF](examples/interview-invoice.pdf) or [sample image](examples/groq-invoice.png). Use **Calcul9 Interview** as the subject and leave the email unread.
2. Run the command below. On the first run, sign in to Google with the **receiving** account and grant read-only access.
3. In the connected QuickBooks sandbox, open **Expenses & Bills → Bills → Unpaid**. For the PDF, look for **DEMO-1001**, **Blue Sky Supplies**, **$125.50**. For the image, look for **GROQ-204**, **North Star Demo Supplies**, **$118.00**.

```powershell
.\.venv\Scripts\python.exe -m calcul9_app gmail-once --provider qbo --max-messages 1 --query 'in:inbox is:unread has:attachment subject:"Calcul9 Interview"'
```

Omit `--provider qbo` to rehearse with the local ledger. For continuous processing, replace `gmail-once` with `gmail-poll` and add `--interval 30`. Stop polling with Ctrl+C. Gmail messages retain their read status. A repeated delivery with the same message ID returns its saved result for that provider.

If the command returns `[]`, check the receiving account, subject, unread status and attachment. If it returns `needs_review`, check the sender allowlist, the extracted fields and any attachment warnings.

## What gets posted

The sandbox bill uses the invoice total as one expense line assigned to the first active Expense account. Calcul9 matches or creates the vendor. It supports positive USD totals and flags conflicting totals for review. Tables can supply the final amount; individual table rows are not posted as itemized expenses. For a multi-invoice email, each attachment must pass extraction before the batch starts posting.

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m examples.invoices25.run_samples
```

The first command runs the offline regression suite, including malformed invoices, duplicate deliveries, mixed attachments and provider failures. The second processes **25 synthetic invoices** through a temporary local ledger: 15 text PDFs with tables, 5 image-only PDFs and 5 PNGs using handwriting-style fonts. Configure Groq to reproduce the recorded OCR run. The runner checks vendor, invoice number and amount against [expected.csv](examples/invoices25/expected.csv) and writes [results.csv](examples/invoices25/results.csv). All 25 matched in the recorded run.

## Repository layout

- [calcul9_app/](calcul9_app/) contains the active CLI, Gmail reader, attachment extraction, orchestrator, local ledger and QuickBooks adapter.
- [examples/](examples/) contains sample emails, invoices and the batch runner. [tests/](tests/) contains the automated regression suite.
- Git ignores the private `.env`, OAuth token and ledger under `data/`, virtual environment, editor settings and local legacy archive `unwanted/`.
