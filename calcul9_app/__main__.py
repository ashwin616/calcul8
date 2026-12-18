from __future__ import annotations

import argparse
import json
from pathlib import Path

from .core import LocalLedger, process_mail


def main():
    parser = argparse.ArgumentParser(description="Calcul9 local-first accounting email demo")
    parser.add_argument("command", choices=["demo", "process", "gmail-once"])
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--max-messages", type=int, default=10)
    parser.add_argument("--provider", choices=["local", "qbo"], default="local")
    args = parser.parse_args()
    provider = None
    if args.provider == "qbo":
        from .qbo import QuickBooksLedger

        provider = QuickBooksLedger()
    if args.command == "gmail-once":
        from .gmail import process_gmail_once

        result = process_gmail_once(max_messages=args.max_messages, provider=provider)
    else:
        path = Path(__file__).parent.parent / "examples" / "list_vendors.eml" if args.command == "demo" else args.path
        if path is None:
            parser.error("process requires an .eml path")
        result = process_mail(path.read_bytes(), LocalLedger(), provider=provider)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
