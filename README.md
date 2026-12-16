# Calcul8

AI-powered email ingestion, document OCR, intent orchestration, and QuickBooks Online automation platform.

---

## Architecture & Project Structure

The project is organized into four core Python packages:

```text
calculate_project/
├── agent_email/              # Microsoft Graph email poller, LLM body cleaner, and AWS Textract OCR agent
├── calculate_common/         # Shared Pydantic models, settings, LLM client, prompts, and email helpers
├── calculate_orchestrator/   # FastAPI + LangGraph service for LLM intent detection and workflow routing
└── quickbook_agent/          # FastAPI service for QuickBooks Online OAuth 2.0 and Accounts/Vendors APIs
```

### Flow Overview
1. **`agent_email`** polls configured Microsoft 365 mailboxes (`auth_destination_emails.csv`), strips HTML/signatures from email bodies using an LLM, OCRs PDF/image attachments via PyMuPDF + AWS Textract, and emits `MessageProcessingResult` objects.
2. **`calculate_orchestrator`** receives user/extracted text via `POST /orchestrator`, detects QuickBooks Online intents with `LLMIntentDetector`, and routes them through `IntentRouter` and LangGraph flows.
3. **`quickbook_agent`** handles QuickBooks Online OAuth 2.0 authentication (`/callback`), automatic token refresh, and exposes REST endpoints for QuickBooks Accounts and Vendors.
4. **`calculate_common`** provides shared Pydantic schemas (`UserMessage`, `OrchestratorResponse`, `Account`, `Vendor`, `Bill`), `Settings`, `LlmClient`, and `email_service`.

---

## Prerequisites

- **Python** 3.10+ (3.12 / 3.13 compatible)
- **Microsoft Azure AD App** with Microsoft Graph Application permissions (`Mail.ReadWrite`) and admin consent for `agent_email`
- **OpenRouter (or OpenAI-compatible) API key** for LLM email cleaning and intent detection
- **AWS credentials** configured for **Amazon Textract** OCR (used by `agent_email/textract_connector.py`)
- **Intuit QuickBooks Online Developer App** (`CLIENT_ID`, `CLIENT_SECRET`, `REDIRECT_URI`) for `quickbook_agent`

---

## Installation

Create and activate a virtual environment from `calculate_project/`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies for the module(s) you want to run:

```powershell
pip install -r agent_email/requirements.txt
pip install -r calculate_orchestrator/requirements.txt
pip install -r quickbook_agent/requirements.txt
```

---

## Configuration

### 1. Root `.env` (`calculate_common` / `agent_email`)
Create a `.env` file in `calculate_project/` (already ignored by `.gitignore`):

```dotenv
# Microsoft Graph / Azure AD
MS_TENANT_ID=your-tenant-id
MS_CLIENT_ID=your-client-id
MS_CLIENT_SECRET=your-client-secret

# LLM / OpenRouter
OPENAI_ROUTER_URL=https://openrouter.ai/api/v1/chat/completions
OPENAI_ROUTER_KEY=your-openrouter-api-key
LLM_MODEL=anthropic/claude-3.5-sonnet

# Email polling settings
POLL_INTERVAL_SECONDS=30
GRAPH_SCOPE=https://graph.microsoft.com/.default
MAIL_FOLDER=inbox
SENT_MAIL_FOLDER=SentItems
INBOX_MAIL_FOLDER=inbox
LOG_LEVEL=INFO

# Optional default sender (used by calculate_common/email/email_service.py)
SENDER_TENANT_ID=your-tenant-id
SENDER_CLIENT_ID=your-client-id
SENDER_CLIENT_SECRET=your-client-secret
SENDER_EMAIL=sender@yourdomain.com
```

### 2. Destination Mailboxes CSV (`agent_email`)
Create `agent_email/auth_destination_emails.csv` (ignored by `.gitignore`) with the following header and one row per mailbox:

```csv
TENANT_ID,CLIENT_ID,CLIENT_SECRET,EMAIL
11111111-2222-3333-4444-555555555555,aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee,your-client-secret,ap@yourdomain.com
```

See [agent_email/README.md](agent_email/README.md) for detailed mailbox permissions, logging, and troubleshooting.

### 3. QuickBooks OAuth `.env` (`quickbook_agent/.env`)
Configure QuickBooks Online credentials in `quickbook_agent/.env` (or root `.env`):

```dotenv
CLIENT_ID=your-quickbooks-client-id
CLIENT_SECRET=your-quickbooks-client-secret
REDIRECT_URI=http://localhost:8000/callback
ENVIRONMENT=sandbox
BASE_URL=https://sandbox-quickbooks.api.intuit.com
REALM_ID=your-realm-id
```

---

## Running the Services

Run commands from the `calculate_project/` root directory (ensuring `PYTHONPATH` includes `.` when running submodules):

### Email Ingestion Agent
```powershell
python agent_email/run_agent.py
```

### AI Orchestrator Service (FastAPI)
```powershell
$env:PYTHONPATH = "."
uvicorn orchestrator:app --app-dir calculate_orchestrator --host 0.0.0.0 --port 8001 --reload
```

### QuickBooks Sync Service (FastAPI)
```powershell
$env:PYTHONPATH = ".;quickbook_agent"
uvicorn quickbook_agent.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## API Endpoints

### `calculate_orchestrator`
| Method | Path | Description |
| :--- | :--- | :--- |
| `POST` | `/orchestrator` | Accepts `UserMessage` (`message`, `realmid`), detects QuickBooks intents via LLM, and routes them through LangGraph workflows. |

### `quickbook_agent`
| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/callback` | Handles the Intuit QuickBooks OAuth 2.0 callback (`code`, `realmId`) and stores access/refresh tokens. |
| `GET` | `/api/accounts/` | Fetches all accounts from QuickBooks Online. |
| `GET` | `/api/vendors/` | Fetches all vendors from QuickBooks Online. |

---

## Testing

Tests for the email agent live in `agent_email/tests/` and `agent_email/test_dir/`:

```powershell
$env:PYTHONPATH = ".;agent_email"
pytest agent_email/tests
```

For integration email flow tests in `agent_email/test_dir/test_email_flow.py`, set `TEST_SENDER_*` and `TEST_RECEIVER_*` environment variables in `.env` before running.

---

## Security Notes

- Never commit `.env`, `quickbook_agent/.env`, or `agent_email/auth_destination_emails.csv` to Git (all are excluded in `.gitignore`).
- Always use least-privilege permissions for Azure AD, AWS IAM (Textract), and QuickBooks Online OAuth apps, and rotate credentials regularly.
