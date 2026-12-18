import json
import os
import tempfile
from pathlib import Path
from typing import Any

DATA_DIR = Path(os.getenv("CALCUL9_DATA_DIR", "data"))


class LocalLedger:
    def __init__(self, path: Path | None = None):
        self.path = path or DATA_DIR / "ledger.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {
            "vendors": [{"id": "v1", "name": "Acme Supplies"}],
            "accounts": [{"id": "a1", "name": "Checking", "balance": 1000.0}],
            "bills": [],
            "processed": {},
        }

    def save(self) -> None:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent, delete=False) as temp:
            json.dump(self.data, temp, indent=2)
            temporary_path = Path(temp.name)
        temporary_path.replace(self.path)

    def execute(self, intent: str, args: dict[str, Any]) -> Any:
        if intent == "list_vendors":
            return self.data["vendors"]
        if intent == "list_accounts":
            return self.data["accounts"]
        if intent == "list_bills":
            return self.data["bills"]
        if intent == "add_vendor":
            name = args["name"]
            existing = next((v for v in self.data["vendors"] if v["name"].casefold() == name.casefold()), None)
            if existing:
                return existing
            vendor = {"id": f"v{len(self.data['vendors']) + 1}", "name": name}
            self.data["vendors"].append(vendor)
            self.save()
            return vendor
        if intent == "create_bill":
            existing = next((b for b in self.data["bills"] if b["invoice_number"] == args["invoice_number"] and b["vendor"].casefold() == args["vendor"].casefold()), None)
            if existing:
                return existing
            bill = {"id": f"b{len(self.data['bills']) + 1}", **args}
            self.data["bills"].append(bill)
            self.save()
            return bill
        raise ValueError(f"Unsupported intent: {intent}")
