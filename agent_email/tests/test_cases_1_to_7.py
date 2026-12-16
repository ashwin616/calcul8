# agent_email/tests/test_cases_1_to_7.py
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Any, List

import pytest

from calculate_common.email.email_service import (
    prepare_attachments,
    send_email,
    poll_for_message,
)
from calculate_common.config import settings
from agent_email.graph_client import GraphClient


CASES_ROOT = Path("agent_email/test_data")
CASES = [CASES_ROOT / f"case_{i}" for i in range(1, 8)]  # case_1 .. case_7


# ---------------- helpers ----------------
def _exists_case_dirs() -> List[Path]:
    return [p for p in CASES if p.exists() and p.is_dir()]


def _read_meta(case_dir: Path) -> Dict[str, Any]:
    meta = {
        "subject": f"C8 Test: {case_dir.name}",
        "body": f"Automated test for {case_dir.name}",
        "to": [],      # allow override by env
        "cc": [],
        "bcc": [],
    }
    meta_path = case_dir / "meta.json"
    if meta_path.exists():
        with open(meta_path, "r", encoding="utf-8") as f:
            meta.update(json.load(f))
    return meta


def _env_list(name: str) -> List[str]:
    """Allow comma/space separated env values (e.g., C8_TEST_TO="a@x.com b@y.com")."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return []
    # split on comma or whitespace
    parts = [p.strip() for chunk in raw.split(",") for p in chunk.split()]
    return [p for p in parts if p]


def _have_receiver_env() -> bool:
    need = [
        "C8_RECEIVER_TENANT_ID",
        "C8_RECEIVER_CLIENT_ID",
        "C8_RECEIVER_CLIENT_SECRET",
        "C8_RECEIVER_EMAIL",
    ]
    return all(os.getenv(k) for k in need)


def _receiver_client() -> GraphClient | None:
    if not _have_receiver_env():
        return None
    return GraphClient(
        os.getenv("C8_RECEIVER_TENANT_ID"),
        os.getenv("C8_RECEIVER_CLIENT_ID"),
        os.getenv("C8_RECEIVER_CLIENT_SECRET"),
        os.getenv("C8_RECEIVER_EMAIL"),
    )


# ---------------- parametrization ----------------
case_ids = [p.name for p in _exists_case_dirs()]
if not case_ids:
    pytest.skip("No case_1..case_7 folders found under agent_email/test_data/", allow_module_level=True)


@pytest.fixture(params=_exists_case_dirs(), ids=case_ids)
def case_dir(request) -> Path:
    return request.param


# ---------------- unit-style test (no network) ----------------
def test_prepare_attachments_shape(case_dir: Path):
    """
    Ensures every case directory produces valid Graph-compatible attachments.
    This is fast and offline.
    """
    attachments = prepare_attachments(case_dir)
    assert attachments, f"No files found or prepared in {case_dir}"

    for a in attachments:
        assert "name" in a and a["name"], "Missing attachment name"
        assert "contentType" in a and a["contentType"], "Missing contentType"
        # your email_service encodes as base64 text:
        assert "contentBytes" in a and isinstance(a["contentBytes"], str) and a["contentBytes"], \
            "contentBytes must be a non-empty base64 string"


# ---------------- live/integration test (optional) ----------------
@pytest.mark.integration
def test_send_email_for_case(case_dir: Path):
    """
    Sends one email per case with all files as attachments using email_service.send_email.
    Recipients:
      - prefer env C8_TEST_TO / C8_TEST_CC / C8_TEST_BCC (comma/space separated)
      - otherwise fall back to meta.json (to/cc/bcc)
    Verification:
      - if receiver env is present, poll the Inbox for the subject and assert it arrives.
    """
    meta = _read_meta(case_dir)

    to_list = _env_list("C8_TEST_TO") or meta.get("to") or []
    cc_list = _env_list("C8_TEST_CC") or meta.get("cc") or []
    bcc_list = _env_list("C8_TEST_BCC") or meta.get("bcc") or []

    assert to_list, (
        f"No recipients. Set env C8_TEST_TO or add 'to' array in {case_dir/'meta.json'}"
    )

    subject = meta.get("subject") or f"C8 Test: {case_dir.name}"
    body = meta.get("body") or f"Automated test for {case_dir.name}"

    # send (prepare_attachments is called inside send_email when 'attachments' is a Path)
    send_email(
        subject=subject,
        body=body,
        to_email=to_list,
        cc_email=cc_list or None,
        bcc_email=bcc_list or None,
        attachments=case_dir,
    )

    # optional verification (Inbox)
    receiver = _receiver_client()
    if receiver:
        inbox_folder = getattr(settings, "INBOX_MAIL_FOLDER", "Inbox")
        found = poll_for_message(receiver, subject, inbox_folder, retries=10, delay=3)
        assert found, f"Email with subject '{subject}' not found in receiver Inbox."



