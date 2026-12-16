import os
import sys
from pathlib import Path
from typing import Tuple

# Ensure project root is on sys.path so we can import agent_email.* when running directly
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import time
from agent_email.doc_utils import ocr_bytes, ALLOWED_IMAGE_EXTS


def process_file(path: Path) -> Tuple[str, str]:
    """
    Process a single file using the new unified ocr_bytes API:
      - If PDF: read bytes and call ocr_bytes(file_bytes=..., filename=path.name)
      - If image (jpg/png/tiff/bmp): read bytes and call ocr_bytes(file_bytes=..., filename=path.name)

    Returns: (extracted_text, detected_type) where detected_type in {"pdf", "image", "unknown", "unsupported"}
    """
    ext = path.suffix.lower()
    if ext == ".pdf":
        with path.open("rb") as f:
            file_bytes = f.read()
        text, typ = ocr_bytes(file_bytes=file_bytes, filename=path.name)
        return text or "", typ

    if ext in ALLOWED_IMAGE_EXTS:
        with path.open("rb") as f:
            file_bytes = f.read()
        text, typ = ocr_bytes(file_bytes=file_bytes, filename=path.name)
        return text or "", typ

    # Unsupported type
    return "", "unsupported"


essential_exts = {".pdf", *ALLOWED_IMAGE_EXTS}

def main() -> None:
    # Target directory containing PDFs and images
    pdfs_dir = Path(__file__).resolve().parent / "pdfs"

    if not pdfs_dir.exists() or not pdfs_dir.is_dir():
        print(f"Directory not found: {pdfs_dir}")
        sys.exit(1)

    print(f"Scanning: {pdfs_dir}")

    total_start = time.perf_counter()
    processed = 0

    for entry in sorted(pdfs_dir.iterdir()):
        if not entry.is_file():
            continue

        ext = entry.suffix.lower()
        if ext not in essential_exts:
            # skip already-generated .txt and any other non-target files
            continue

        try:
            print(f"\nProcessing: {entry.name}")
            start = time.perf_counter()
            text, typ = process_file(entry)
            elapsed = time.perf_counter() - start
            print(f" - Detected type: {typ}")
            print(f" - Extracted characters: {len(text)}")
            print(f" - Time taken: {elapsed:.3f}s")

            # Save output as <filename>.txt in the same directory
            out_path = entry.with_suffix(".txt")
            out_path.write_text(text, encoding="utf-8", errors="ignore")
            print(f" - Saved: {out_path.name}")
            processed += 1

        except Exception as e:
            print(f" ! Failed on {entry.name}: {e}")

    total_elapsed = time.perf_counter() - total_start
    print(f"\nCompleted processing {processed} file(s) in {total_elapsed:.3f}s")


if __name__ == "__main__":
    main()
