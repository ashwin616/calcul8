# Calcul9: local-first email accounting example

This rebuilt example reads an email, extracts PDF or image text, recognizes a small set of accounting requests, and applies them to a persistent local ledger. It runs without an API key. Gmail and a QuickBooks sandbox are optional integrations. The older `agent_email/`, `calculate_orchestrator/`, `quickbook_agent/`, and `calculate_common/` packages remain in the repository as legacy code; the working entry point is `calcul9_app`.

## Run locally

Use Python 3.10 or newer from the repository root. On Windows, `py -3` can replace `python` in these commands:

```powershell
python -m calcul9_app demo
python -m calcul9_app process examples/add_vendor.eml
python -m calcul9_app process examples/invoice.eml
python -m calcul9_app demo
python -m unittest discover -s tests
```

The first command lists the sample vendor. The second adds a vendor. The third records a sample bill. Results and processed email IDs are stored in `data/ledger.json`, which Git ignores. Reprocessing the same message ID returns its saved result instead of applying it again. Delete `data/ledger.json` to reset the *sample* ledger.

Supported commands in an email subject or body are `Add vendor: NAME`, `list vendors`, `list accounts`, and `list bills`. An invoice with lines like `Vendor: NAME`, `Invoice Number: NUMBER`, and `Total: 125.50` creates a bill in the local ledger. The same lines can come from an extracted PDF. Missing fields and other requests return `needs_review`. Payments are not implemented. A failed or unsupported attachment also yields `needs_review` before any ledger action.

## PDF and image extraction

Install the Python dependency:

```powershell
python -m pip install -r requirements.txt
```

Text PDFs use PyMuPDF directly. For scanned PDFs and `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, or `.bmp` images, install the open-source Tesseract executable and put it on `PATH`, or set `TESSERACT_CMD` to its full path. If OCR is unavailable, the result says `needs_review`; it does not silently use empty text. The two included demo emails have no attachments and need no installed packages.

## Gmail integration

1. Create a Google Cloud project, enable the Gmail API, configure the OAuth consent screen, and create a **Desktop app** OAuth client. For a testing app, add your Gmail address as a test user.
2. Install `python -m pip install -r requirements-gmail.txt`.
3. Put the client ID and secret in the root `.env` as `GMAIL_CLIENT_ID` and `GMAIL_CLIENT_SECRET`. Set `CALCUL9_ALLOWED_SENDERS` to a comma-separated list of addresses authorized to trigger ledger actions, such as `billing@example.com`. See [.env.example](.env.example) for the key names. Existing environment variables take precedence over `.env`.
4. Run `python -m calcul9_app gmail-once`. A browser opens for consent on the first run. The OAuth token is saved in `data/gmail_token.json` and ignored by Git.

The integration requests `gmail.readonly`, fetches up to 10 unread messages per run, and never changes their read status. Only messages from allowed senders can act on the ledger; without the setting, every message needs review. The local ledger records processed Gmail IDs to prevent repeated actions. Review results with `needs_review` manually; they are not recorded as processed, so the next run will return them again.

## Optional QuickBooks sandbox

The local ledger is the default. To make supported commands call a QuickBooks sandbox instead, put `QB_REALM_ID` and a valid OAuth `QB_ACCESS_TOKEN` in the root `.env`, then run `python -m calcul9_app process examples/list_vendors.eml --provider qbo`. `QB_BASE_URL` defaults to `https://sandbox-quickbooks.api.intuit.com`. The adapter supports vendor, account, and bill queries and vendor creation. Invoice bill creation is local only; a QBO invoice request returns `needs_review`. The adapter uses an existing access token and does not implement OAuth authorization or refresh; obtain a fresh sandbox token when it expires.

## Limits

This is a demonstrable workflow, not a production bookkeeping service. The JSON ledger is for one local process, and the intent parser only accepts the commands and invoice format listed above. The legacy services are not used by the rebuilt entry point.
