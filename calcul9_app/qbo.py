"""Optional QuickBooks sandbox adapter using an existing OAuth access token."""
from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

import requests


class QuickBooksLedger:
    def __init__(self):
        self.realm_id = os.getenv("QB_REALM_ID", "").strip()
        self.access_token = os.getenv("QB_ACCESS_TOKEN", "").strip()
        if not self.realm_id or not self.access_token:
            raise ValueError("Set QB_REALM_ID and QB_ACCESS_TOKEN in the root .env before using --provider qbo")
        self.base_url = os.getenv("QB_BASE_URL") or "https://sandbox-quickbooks.api.intuit.com"

    def _refresh(self):
        client_id = os.getenv("QB_CLIENT_ID")
        secret = os.getenv("QB_CLIENT_SECRET")
        refresh = os.getenv("QB_REFRESH_TOKEN")
        if not all((client_id, secret, refresh)):
            raise ValueError("QuickBooks authorization expired. Set QB_CLIENT_ID, QB_CLIENT_SECRET and QB_REFRESH_TOKEN in .env")
        response = requests.post(
            "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer",
            auth=(client_id, secret), data={"grant_type": "refresh_token", "refresh_token": refresh},
            headers={"Accept": "application/json"}, timeout=30,
        )
        response.raise_for_status()
        tokens = response.json()
        updates = {"QB_ACCESS_TOKEN": tokens["access_token"], "QB_REFRESH_TOKEN": tokens["refresh_token"]}
        path = Path(__file__).resolve().parent.parent / ".env"
        lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
        lines = [line for line in lines if line.partition("=")[0].strip() not in updates]
        lines.extend(f"{k}={v}" for k, v in updates.items())
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=".env.", delete=False) as tmp:
            tmp.write("\n".join(lines) + "\n")
        os.replace(tmp.name, path)
        os.environ.update(updates)
        self.access_token = updates["QB_ACCESS_TOKEN"]

    def _request(self, method: str, path: str, **kwargs):
        for attempt in range(2):
            response = self._send(method, path, **kwargs)
            if attempt == 0 and response.status_code == 401:
                self._refresh()
                continue
            response.raise_for_status()
            return response.json()

    def _send(self, method: str, path: str, **kwargs):
        return requests.request(
            method,
            f"{self.base_url}/v3/company/{self.realm_id}/{path}",
            headers={"Authorization": f"Bearer {self.access_token}", "Accept": "application/json"},
            timeout=30,
            **kwargs,
        )

    def execute(self, intent: str, args: dict):
        if intent == "create_bill":
            if self.base_url.rstrip("/") != "https://sandbox-quickbooks.api.intuit.com":
                raise ValueError("Invoice posting is enabled only for the QuickBooks sandbox")
            account = self._request("GET", "query", params={"query": "SELECT * FROM Account WHERE AccountType = 'Expense' AND Active = true MAXRESULTS 1"})
            accounts = account.get("QueryResponse", {}).get("Account", [])
            if not accounts:
                raise ValueError("Create an active Expense account in the sandbox first")
            vendors = self.execute("list_vendors", {})
            vendor = next((v for v in vendors if v["DisplayName"].casefold() == args["vendor"].casefold()), None)
            if vendor is None:
                vendor = self.execute("add_vendor", {"name": args["vendor"]})
            bill = {
                "VendorRef": {"value": vendor["Id"]},
                "DocNumber": args["invoice_number"],
                "Line": [{"Amount": args["amount"], "DetailType": "AccountBasedExpenseLineDetail",
                          "AccountBasedExpenseLineDetail": {"AccountRef": {"value": accounts[0]["Id"]}}}],
            }
            request_id = uuid.uuid5(uuid.NAMESPACE_URL, f"{self.realm_id}/{vendor['Id']}/{args['invoice_number']}")
            return self._request("POST", "bill", json=bill, params={"requestid": str(request_id)})["Bill"]
        entities = {"list_vendors": "Vendor", "list_accounts": "Account", "list_bills": "Bill"}
        if intent in entities:
            entity = entities[intent]
            result = self._request("GET", "query", params={"query": f"SELECT * FROM {entity}"})
            return result.get("QueryResponse", {}).get(entity, [])
        if intent == "add_vendor":
            return self._request("POST", "vendor", json={"DisplayName": args["name"]}).get("Vendor")
        raise ValueError(f"Unsupported intent: {intent}")
