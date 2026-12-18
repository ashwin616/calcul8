from __future__ import annotations

import argparse
import json
from pathlib import Path

from .core import LocalLedger, process_mail


def main():
    parser = argparse.ArgumentParser(description="Calcul9 local-first accounting email demo")
    parser.add_argument("command", choices=["demo", "process", "gmail-once", "gmail-poll"])
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--max-messages", type=int, default=10)
    parser.add_argument("--interval", type=int, default=30, help="Seconds between Gmail polling cycles")
    parser.add_argument("--query", default="is:unread", help="Gmail search filter")
    parser.add_argument("--provider", choices=["local", "qbo"], default="local")
    args = parser.parse_args()
    if args.interval < 1 or not 1 <= args.max_messages <= 500:
        parser.error("interval must be positive and max-messages must be 1 to 500")
    provider = None
    if args.provider == "qbo":
        from .qbo import QuickBooksLedger

        provider = QuickBooksLedger()
    if args.command == "gmail-poll":
        from .gmail import poll_gmail

        try:
            for result in poll_gmail(args.query, args.max_messages, args.interval, provider):
                print(json.dumps(result, indent=2), flush=True)
        except KeyboardInterrupt:
            pass
        return
    if args.command == "gmail-once":
        from .gmail import process_gmail_once

        result = process_gmail_once(max_messages=args.max_messages, query=args.query, provider=provider)
    else:
        path = Path(__file__).parent.parent / "examples" / "list_vendors.eml" if args.command == "demo" else args.path
        if path is None:
            parser.error("process requires an .eml path")
        result = process_mail(path.read_bytes(), LocalLedger(), provider=provider)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
