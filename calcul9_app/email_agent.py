import email
import os
import re
import shutil
import subprocess
import tempfile
from email import policy
from html import unescape
from pathlib import Path

from .models import Attachment, ParsedMail


def _plain_html(value: str) -> str:
    value = re.split(r"(?is)<blockquote\b", value, maxsplit=1)[0]
    value = re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1>", "", value)
    value = re.sub(r"(?i)<(?:br|/p|/div)\b[^>]*>", "\n", value)
    return unescape(re.sub(r"<[^>]+>", "", value)).strip()


def _tesseract(image: bytes) -> str:
    executable = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    if not executable:
        raise RuntimeError("Tesseract is unavailable; install it or set TESSERACT_CMD")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "image.png"
        path.write_bytes(image)
        result = subprocess.run([executable, str(path), "stdout"], capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "Tesseract failed")
        return result.stdout.strip()


def _ocr(image: bytes) -> str:
    if os.getenv("GROQ_API_KEY"):
        from .groq_invoice import transcribe
        return transcribe(image)
    return _tesseract(image)


def extract_attachment(filename: str, payload: bytes) -> Attachment:
    suffix = Path(filename).suffix.lower()
    if not payload:
        return Attachment(filename, "", "Empty attachment")
    try:
        if suffix == ".pdf":
            import pymupdf as fitz

            with fitz.open(stream=payload, filetype="pdf") as document:
                pages = []
                for page in document:
                    text = page.get_text().strip()
                    if not text:
                        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                        text = _ocr(pix.tobytes("png"))
                    pages.append(text)
                return Attachment(filename, "\n".join(pages).strip())
        if suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}:
            if os.getenv("GROQ_API_KEY"):
                import pymupdf
                with pymupdf.open(stream=payload, filetype=suffix[1:]) as image:
                    payload = image[0].get_pixmap(dpi=150).tobytes("png")
            return Attachment(filename, _ocr(payload))
        return Attachment(filename, "", "Unsupported attachment type")
    except (ImportError, OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        return Attachment(filename, "", str(exc))


def parse_eml(raw: bytes, message_id: str | None = None) -> ParsedMail:
    message = email.message_from_bytes(raw, policy=policy.default)
    plain = []
    html = []
    attachments = []
    for part in message.walk():
        if part.is_multipart():
            continue
        filename = part.get_filename()
        if filename:
            attachments.append(extract_attachment(filename, part.get_payload(decode=True) or b""))
        elif part.get_content_type() in {"text/plain", "text/html"}:
            try:
                content = part.get_content()
            except LookupError:
                content = (part.get_payload(decode=True) or b"").decode("utf-8", errors="replace")
            if part.get_content_type() == "text/plain":
                plain.append(content)
            else:
                html.append(_plain_html(content))
    return ParsedMail(
        message_id=message_id or str(message.get("Message-ID") or "").strip("<>"),
        sender=str(message.get("From") or ""),
        subject=str(message.get("Subject") or ""),
        body=_latest_reply("\n".join(plain or html)),
        attachments=attachments,
    )


def _latest_reply(body: str) -> str:
    lines = []
    for line in body.splitlines():
        if re.match(r"^(?:--\s*$|-----Original Message-----|On .+ wrote:\s*$)", line, re.I):
            break
        if not line.lstrip().startswith(">"):
            lines.append(line)
    return "\n".join(lines).strip()
