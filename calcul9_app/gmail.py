"""Optional Gmail reader. OAuth scope is read-only; local IDs prevent repeats."""
from __future__ import annotations

import base64
import os
import logging
import time
from email.utils import parseaddr
from pathlib import Path

from .core import LocalLedger, process_mail

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def gmail_service(credentials_path: Path = Path("credentials.json"), token_path: Path = Path("data/gmail_token.json")):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    client_id = os.getenv("GMAIL_CLIENT_ID")
    client_secret = os.getenv("GMAIL_CLIENT_SECRET")
    if not (client_id and client_secret) and not credentials_path.exists():
        raise FileNotFoundError("Set GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET in .env, or provide credentials.json")
    credentials = Credentials.from_authorized_user_file(str(token_path), SCOPES) if token_path.exists() else None
    if not credentials or not credentials.valid:
        if credentials and credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
        else:
            if client_id and client_secret:
                config = {"installed": {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "project_id": os.getenv("GMAIL_PROJECT_ID") or "calcul9-local",
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": ["http://localhost"],
                }}
                flow = InstalledAppFlow.from_client_config(config, SCOPES)
            else:
                flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), SCOPES)
            credentials = flow.run_local_server(port=0)
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(credentials.to_json(), encoding="utf-8")
    return build("gmail", "v1", credentials=credentials, cache_discovery=False)


def process_gmail_once(max_messages: int = 10, query: str = "is:unread", ledger: LocalLedger | None = None, provider=None, *, service=None, page_token=None):
    service = service or gmail_service()
    ledger = ledger or LocalLedger()
    allowed_senders = {address.strip().casefold() for address in os.getenv("CALCUL9_ALLOWED_SENDERS", "").split(",") if address.strip()}
    page = service.users().messages().list(userId="me", q=query, maxResults=max_messages, pageToken=page_token).execute()
    return _process_page(page, service, ledger, provider, allowed_senders)


def _process_page(page, service, ledger, provider, allowed_senders, *, skip_processed=False):
    results = []
    for item in page.get("messages", []):
        gmail_id = item["id"]
        key = f"{'qbo' if provider else 'local'}:{gmail_id}"
        if key in ledger.data["processed"]:
            cached = ledger.data["processed"][key]
            if not skip_processed and parseaddr(cached["message"]["sender"])[1].casefold() in allowed_senders:
                results.append(cached)
            continue
        message = service.users().messages().get(userId="me", id=gmail_id, format="raw").execute()
        raw = base64.urlsafe_b64decode(message["raw"] + "==")
        results.append(process_mail(raw, ledger, message_id=gmail_id, provider=provider, allowed_senders=allowed_senders))
    return results


def poll_gmail(query, batch_size, interval, provider):
    from googleapiclient.errors import HttpError
    service = gmail_service()
    ledger = LocalLedger()
    allowed = {s.strip().casefold() for s in os.getenv("CALCUL9_ALLOWED_SENDERS", "").split(",") if s.strip()}
    while True:
        token = None
        while True:
            try:
                page = service.users().messages().list(userId="me", q=query, maxResults=batch_size, pageToken=token).execute()
            except (HttpError, OSError) as exc:
                if isinstance(exc, HttpError) and exc.resp.status not in (408, 429, 500, 502, 503, 504):
                    raise
                logging.warning("Gmail list failed (%s); retrying next cycle", type(exc).__name__)
                break
            for item in page.get("messages", []):
                try:
                    yield from _process_page({"messages": [item]}, service, ledger, provider, allowed, skip_processed=True)
                except (HttpError, OSError, ValueError, RuntimeError, KeyError) as exc:
                    logging.warning("Gmail message %s failed (%s)", item["id"], type(exc).__name__)
            token = page.get("nextPageToken")
            if not token:
                break
        time.sleep(interval)
