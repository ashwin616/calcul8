import requests
from calculate_common.models.account import Account

class AccountService:
    """Service to interact with QuickBooks Accounts API"""

    def __init__(self, qb_client):
        self.qb_client = qb_client

    def get_accounts(self):
        """Fetch list of accounts from QuickBooks"""
        self.qb_client.refresh_tokens_if_needed()
        url = f"{self.qb_client.base_url}/v3/company/{self.qb_client.realm_id}/query?query=SELECT * FROM Account"
        headers = {"Authorization": f"Bearer {self.qb_client.access_token}", "Accept": "application/json"}
        res = requests.get(url, headers=headers)
        res.raise_for_status()
        accounts_data = res.json().get("QueryResponse", {}).get("Account", [])
        return [Account(**acc) for acc in accounts_data]

