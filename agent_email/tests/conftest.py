# agent_email/tests/conftest.py
from __future__ import annotations
import json, os
from pathlib import Path
from datetime import datetime
import pytest

LOG_PATH = Path(os.getenv("C8_EMAIL_TEST_LOG", "agent_email/tests/email_test_results.txt"))
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

def _subject_from_meta(case_dir: Path | None) -> str:
    if not case_dir: return ""
    p = case_dir / "meta.json"
    if p.exists():
        try: return json.loads(p.read_text(encoding="utf-8")).get("subject","")
        except Exception: return ""
    return ""

@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when != "call":
        return

    case_dir = item.funcargs.get("case_dir") if hasattr(item, "funcargs") else None
    subject = _subject_from_meta(case_dir)
    err = ""
    if rep.failed:
        try:
            err = getattr(rep.longrepr, "reprcrash", None).message  # type: ignore[attr-defined]
        except Exception:
            err = str(rep.longrepr) if rep.longrepr else "FAILED"

    line = " | ".join([
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        item.nodeid,
        rep.outcome.upper(),
        getattr(case_dir, "name", ""),
        subject,
        err.replace("\n", " ")[:500],
    ])
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
