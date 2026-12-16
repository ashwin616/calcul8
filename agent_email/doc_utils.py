import io
import os
import tempfile
from typing import Iterable, List, Optional, Tuple

import fitz  # PyMuPDF
from agent_email.textract_connector import get_ocr_text
from log_utils import logger, timeit

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ""}
PAGE_DELIM = "\n\nNEXT PAGE\n"
DEFAULT_REGION = "us-east-1"


def _is_pdf(content_type: Optional[str], filename: Optional[str]) -> bool:
    if filename and os.path.splitext(filename)[1].lower() == ".pdf":
        return True
    return False


def _image_suffix_from(content_type: Optional[str], filename: Optional[str]) -> Optional[str]:
    if filename:
        ext = os.path.splitext(filename)[1].lower()
        if ext in ALLOWED_IMAGE_EXTS:
            return ext

    return None



@timeit("pdf_utils._render_pdf_bytes_to_temp_images")
def _render_pdf_bytes_to_temp_images(pdf_bytes: bytes, zoom: float = 2.0) -> List[str]:
    if not pdf_bytes:
        logger.warning("Empty PDF bytes provided to renderer.")
        return []

    image_paths: List[str] = []
    doc = None
    try:
        doc = fitz.open(stream=io.BytesIO(pdf_bytes), filetype="pdf")
        for page_index in range(len(doc)):
            page = doc.load_page(page_index)
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)

            with tempfile.NamedTemporaryFile(delete=False, suffix=f"_p{page_index + 1}.png") as tmp:
                tmp_path = tmp.name
            pix.save(tmp_path)
            image_paths.append(tmp_path)

        return image_paths
    finally:
        if doc is not None:
            doc.close()


def _cleanup_temp_files(paths: Iterable[str]) -> None:
    for p in paths:
        try:
            os.remove(p)
        except FileNotFoundError:
            pass
        except Exception as exc:
            logger.debug("Failed to remove temp file {}: {}", p, exc)


@timeit("pdf_utils.ocr_pdf_bytes")
def ocr_pdf_bytes(pdf_bytes: bytes, *, region: str = DEFAULT_REGION) -> str:
    if not pdf_bytes:
        return ""

    page_image_paths = _render_pdf_bytes_to_temp_images(pdf_bytes, zoom=2.0)
    try:
        page_texts: List[str] = []
        for path in page_image_paths:
            text = get_ocr_text(path, region=region) or ""
            text = text.strip()
            if text:
                page_texts.append(text)
        return PAGE_DELIM.join(page_texts)
    finally:
        _cleanup_temp_files(page_image_paths)


@timeit("pdf_utils.ocr_image_bytes")
def ocr_image_bytes(
    image_bytes: bytes,
    *,
    region: str = DEFAULT_REGION,
    temp_suffix: str = ".png",
) -> str:
    if not image_bytes:
        return ""

    with tempfile.NamedTemporaryFile(delete=False, suffix=temp_suffix) as tmp:
        tmp_path = tmp.name
        tmp.write(image_bytes)

    try:
        return (get_ocr_text(tmp_path, region=region) or "").strip()
    finally:
        _cleanup_temp_files([tmp_path])


@timeit("pdf_utils.ocr_bytes")
def ocr_bytes(
    file_bytes: bytes,
    *,
    content_type: Optional[str] = None,
    filename: Optional[str] = None,
    region: str = DEFAULT_REGION,
) -> Tuple[str, str]:
    if not file_bytes:
        return "", "unknown"

    try:
        if _is_pdf(content_type, filename):
            text = ocr_pdf_bytes(file_bytes, region=region)
            return text, "pdf"
        else:
            suffix = _image_suffix_from(content_type, filename)
            if not suffix:
                logger.warning("file type not supported for {} ({} )", filename, content_type)
                return "", content_type
            else:
                text = ocr_image_bytes(file_bytes, region=region, temp_suffix=suffix)
            return text, "image"
    except Exception as exc:
        logger.exception("OCR failed (content_type={}, filename={}): {}", content_type, filename, exc)
        return "", "unknown"
