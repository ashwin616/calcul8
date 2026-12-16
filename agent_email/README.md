# agent_email — Email Ingestion and Extraction Agent

This module continuously polls one or more Microsoft 365 mailboxes, cleans and reads incoming emails, OCRs PDF/image attachments, and returns a structured result you can consume downstream (e.g., in an orchestrator or accounting pipeline).

It is designed to:
- Connect to multiple destination mailboxes (configured via a CSV file)
- Fetch unread messages from a target folder (default: `inbox`)
- Clean the email body (strip HTML/quotes/signatures) using an LLM
- OCR and extract text from PDF/image attachments
- Aggregate the information into `MessageProcessingResult` objects
- Mark messages as read once processed
- Log operational and performance metrics


## Contents
- Overview and Architecture
- Features
- Prerequisites
- Installation
- Configuration
  - Environment variables (`.env`)
  - Destination mailboxes CSV (`auth_destination_emails.csv`)
- Running the agent
- Outputs and data models
- Logging and metrics
- Attachment processing (OCR)
- Troubleshooting
- FAQ


## Overview and Architecture

Core modules and responsibilities:
- `run_agent.py` — entry point: sets up logging and runs an infinite poll loop.
- `agent.py` — `AgentForEmail` orchestrates fetching messages, cleaning bodies, processing attachments, and marking messages as read.
- `graph_client.py` — thin Microsoft Graph client bound to each destination mailbox (created per CSV row). Handles `list_messages`, `download_attachment`, `mark_as_read`.
- `langgraph_client.py` — LLM client (OpenRouter-compatible) used for email body cleaning and document interpretation.
- `pdf_utils.py` — OCR utilities. Converts PDFs to images with PyMuPDF (`fitz`) and uses `textract_connector.get_ocr_text` to extract text.
- `auth_dest_email_utils.py` — helpers and constants for the mailboxes CSV (path and operations).
- `log_utils.py` — Loguru-based structured logging and perf timers (`PERF` level).
- `models.py` — Pydantic v2 models for the agent outputs.

High-level flow:
1. `run_agent.py` starts, configures logging, and instantiates `AgentForEmail`.
2. For each configured mailbox (from `auth_destination_emails.csv`), `GraphClient.list_messages` fetches unread messages.
3. `AgentForEmail` cleans the HTML email body via `preclean_html` + `LangGraphClient.clean_email_body`.
4. Attachments (PDFs or images) are downloaded and OCR’d via `pdf_utils.ocr_bytes`.
5. A `MessageProcessingResult` is produced and the message is marked as read.
6. Results are logged. You can integrate these objects with your downstream system.


## Features
- Multiple mailboxes via simple CSV config
- Per-mailbox Azure AD app credentials (Application permissions; no delegated user needed)
- Robust error and timeout handling around Graph calls
- Email body cleaning using LLM for better signal extraction
- OCR for PDFs and common image formats
- Structured outputs with Pydantic models
- Rich logging and performance metrics


## Prerequisites
- Python 3.10+ (3.12 tested)
- Azure AD application(s) with Microsoft Graph Application permissions for mail access (see below)
- An OpenRouter (or compatible) endpoint and API key for LLM functions (optional but recommended for best body cleaning)
- AWS credentials (or other backend supported by `textract_connector.get_ocr_text`) for OCR

Microsoft Graph permissions (Application permissions suggested):
- To read mail: `Mail.Read` or `Mail.ReadBasic`
- To mark as read (PATCH `isRead`): `Mail.ReadWrite` (recommended)
- Grant admin consent and ensure the service principal has access to the target mailboxes


## Installation
1. Create and activate a virtual environment.
   - Windows (PowerShell):
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```
2. Install dependencies. This project uses (non‑exhaustive): `requests`, `pydantic-settings`, `pydantic>=2`, `loguru`, `PyMuPDF` (imported as `fitz`).
   If you have a root `requirements.txt` (recommended), then:
   ```bash
   pip install -r requirements.txt
   ```
   Or install individually:
   ```bash
   pip install requests pydantic-settings "pydantic>=2" loguru PyMuPDF
   ```


## Configuration

### 1) Environment variables (.env)
`agent_email/config.py` defines configuration via `pydantic_settings.BaseSettings`. Create an `.env` file at the repository root or inside `agent_email/`.

Example `.env`:
```dotenv
# LLM / OpenRouter
OPENAI_ROUTER_URL=https://openrouter.ai/api/v1/chat/completions
OPENAI_ROUTER_KEY=sk-REPLACE_ME
LLM_MODEL=anthropic/claude-3.5-sonnet

# Agent behavior
POLL_INTERVAL_SECONDS=30
GRAPH_SCOPE=https://graph.microsoft.com/.default
MAIL_FOLDER=inbox
LOG_LEVEL=INFO
```
Notes:
- Do NOT commit real secrets. Use placeholders locally and secret managers in CI/CD.
- `OPENAI_ROUTER_*` are optional; if not provided, the agent will fall back to a dummy LLM response for `interpret_document_and_email` and skip advanced cleaning.

### 2) Destination mailboxes CSV
The agent reads per-mailbox credentials from a CSV at:
```
agent_email/auth_destination_emails.csv
```
Expected headers (in this exact order):
```
TENANT_ID,CLIENT_ID,CLIENT_SECRET,EMAIL
```
Each row defines one mailbox and its associated Azure AD app credentials (Application permissions) used to access that mailbox via Microsoft Graph.

Example `auth_destination_emails.csv`:
```csv
TENANT_ID,CLIENT_ID,CLIENT_SECRET,EMAIL
11111111-2222-3333-4444-555555555555,aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee,super-secret-value,ap@yourdomain.com
11111111-2222-3333-4444-555555555555,ffffffff-1111-2222-3333-444444444444,another-secret,ap2@yourdomain.com
```
Helpers available in `auth_dest_email_utils.py`:
- `add_destination_auth_email(tenant_id, client_id, client_secret, email)`
- `delete_destination_auth_email(identifier)`


## Running the agent
From the project root:
```bash
python -m agent_email.run_agent
```
Or directly:
```bash
python agent_email/run_agent.py
```
Behavior:
- Initializes logging to `agent_email/logs/`
- Ensures the CSV exists (creates it if missing with the correct headers)
- Enters a poll loop. Each cycle:
  - Lists unread messages from `MAIL_FOLDER` for each configured mailbox
  - Processes up to 10 messages per cycle (tunable in code)
  - Logs results and performance metrics

To stop, press Ctrl+C.


## Outputs and data models
`models.py` contains Pydantic v2 models used by the agent.

- Combined snippet:
  ```python
  from typing import List, Optional, Dict, Any
  from pydantic import BaseModel, Field

  class AttachmentParseResult(BaseModel):
      filename: str
      text: str
      type: str  # "pdf" | "image" | "unknown"

  class MessageProcessingResult(BaseModel):
      message_id: str
      subject: Optional[str] = None
      body: str  # cleaned email body
      from_: Optional[Dict[str, Any]] = Field(None, alias="from")
      mailbox: str  # receiver's email
      llm_output: List[AttachmentParseResult] = Field(default_factory=list)
      attachments: List[AttachmentParseResult] = Field(default_factory=list)
      attachment_text: Optional[str] = None
  ```

Each `poll_cycle` logs processed messages. You can import `AgentForEmail` and call `process_unread_emails()` to receive the list of `MessageProcessingResult` in‑process.


## Logging and metrics
Logging is implemented in `log_utils.py` using Loguru.
- App logs: `agent_email/logs/agent_email.log`
- Perf logs: `agent_email/logs/agent_email_perf.log` (uses custom `PERF` level)

You can control verbosity via `LOG_LEVEL` in `.env`. Perf timers are available as decorators (`@timeit`) and as a context manager (`perf_timer("name")`).


## Attachment processing (OCR)
- PDFs are rendered to images with PyMuPDF (`fitz`) and OCR’d page‑by‑page.
- Images with extensions in `{.jpg, .jpeg, .png, .tiff, .tif, .bmp}` are OCR’d directly.
- OCR backend is provided by `agent_email.textract_connector.get_ocr_text` (AWS Textract expected). Configure your AWS credentials per your environment.
- Return value of `ocr_bytes(...)` is a tuple `(text, kind)` where `kind` is `"pdf"` or `"image"`.


## Troubleshooting
- 403 Forbidden / 401 Unauthorized when calling Graph:
  - Confirm the correct Application permissions (e.g., `Mail.ReadWrite`).
  - Ensure admin consent is granted in Azure and the app can access the mailbox.
  - Verify `TENANT_ID / CLIENT_ID / CLIENT_SECRET` in the CSV.
- 404 Not Found on mailbox endpoints:
  - The `EMAIL` may not exist or isn’t accessible to the app principal.
- Timeouts to Microsoft Graph:
  - Check network connectivity and Graph service status. Timeouts default to 10–30s in code.
- OCR returns empty text:
  - Ensure the attachment is a supported format. Verify `textract_connector` is configured and the file is legible.
- LLM cleaning returns empty output:
  - Verify `OPENAI_ROUTER_URL` and `OPENAI_ROUTER_KEY`. You can run without LLM cleaning if needed; the `preclean_html` still strips basic HTML.
- Nothing happens / no messages processed:
  - Only unread messages are processed. Clear the `isRead` flag or send new emails to the mailbox and folder configured by `MAIL_FOLDER`.


## FAQ
- Can I target a different mail folder (e.g., Rules move invoices to a subfolder)?
  - Yes. Set `MAIL_FOLDER` in `.env` (e.g., `MAIL_FOLDER=Invoices`).
- Does the agent mutate messages?
  - Yes, it marks processed messages as read via `GraphClient.mark_as_read`.
- How do I change the LLM prompt for interpreting invoices?
  - `AgentForEmail` looks for a prompt at `../prompts/invoice_prompt.txt` relative to this folder. If not found, it falls back to a minimal template.
- How do I add more mailboxes?
  - Append rows to `agent_email/auth_destination_emails.csv` with the correct headers and credentials.
- Where do logs go?
  - `agent_email/logs/agent_email.log` and `agent_email/logs/agent_email_perf.log`.


## Security notes
- Never commit real secrets (`CLIENT_SECRET`, `OPENAI_ROUTER_KEY`, AWS keys). Prefer `.env` and secret managers.
- Scoped least privilege: grant only the minimal Graph permissions needed and rotate credentials regularly.
