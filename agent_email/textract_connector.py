from __future__ import annotations

import sys
from agent_email.models import OcrResult
from typing import Optional, List

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError


def _collect_lines_from_blocks(blocks: List[dict]) -> str:
    return "\n".join(
        b["Text"] for b in blocks
        if b.get("BlockType") == "LINE" and "Text" in b
    )


class TextractConnector:
    def __init__(
            self,
            region_name: Optional[str] = "us-east-1",
            profile_name: Optional[str] = None,
            max_retries: int = 3,
            timeout_s: int = 60,
    ) -> None:
        session = boto3.Session(profile_name=profile_name) if profile_name else boto3.Session()
        config = Config(
            retries={"max_attempts": max_retries, "mode": "standard"},
            connect_timeout=timeout_s,
            read_timeout=timeout_s,
        )
        self._client = session.client("textract", region_name=region_name, config=config)

    def ocr_local_file(self, path: str) -> OcrResult:
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError as e:
            raise RuntimeError(f"Failed to read file: {path} ({e})") from e
        return self.ocr_bytes(data)

    def ocr_bytes(self, data: bytes) -> OcrResult:
        try:
            resp = self._client.detect_document_text(Document={"Bytes": data})
            text = _collect_lines_from_blocks(resp.get("Blocks", []))
            return OcrResult(text=text)
        except (BotoCoreError, ClientError) as e:
            raise RuntimeError(f"Textract detect_document_text failed: {e}") from e


def get_ocr_text(image_path: str, *, region: Optional[str] = 'None', profile: Optional[str] = None) -> str:
    """
    returns the full OCR text from a local file.
    """
    tx = TextractConnector(region_name=region, profile_name=profile)
    res = tx.ocr_local_file(image_path)
    return res.text
