"""Optional QuickBooks sandbox adapter using an existing OAuth access token."""
from __future__ import annotations

import os

import requests


class QuickBooksLedger:
    def __init__(self):
        self.realm_id = os.getenv("QB_REALM_ID", "").strip()
        self.access_token = os.getenv("QB_ACCESS_TOKEN", "").strip()
        if not self.realm_id or not self.access_token:
            raise ValueError("Set QB_REALM_ID and QB_ACCESS_TOKEN in the root .env before using --provider qbo")
        self.base_url = os.getenv("QB_BASE_URL") or "https://sandbox-quickbooks.api.intuit.com"

    def _request(self, method: str, path: str, **kwargs):
        response = requests.request(
            method,
            f"{self.base_url}/v3/company/{self.realm_id}/{path}",
            headers={"Authorization": f"Bearer {self.access_token}", "Accept": "application/json"},
            timeout=30,
            **kwargs,
        )
        response.raise_for_status()
        return response.json()

    def execute(self, intent: str, args: dict):
        entities = {"list_vendors": "Vendor", "list_accounts": "Account", "list_bills": "Bill"}
        if intent in entities:
            entity = entities[intent]
            result = self._request("GET", "query", params={"query": f"SELECT * FROM {entity}"})
            return result.get("QueryResponse", {}).get(entity, [])
        if intent == "add_vendor":
            return self._request("POST", "vendor", json={"DisplayName": args["name"]}).get("Vendor")
        raise ValueError(f"Unsupported intent: {intent}")
