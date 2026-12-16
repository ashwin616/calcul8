import os, json, requests, time
from dotenv import load_dotenv
from intuitlib.client import AuthClient
from intuitlib.enums import Scopes

load_dotenv()

class QuickBooksClient:
    def __init__(self):
        self.client_id = os.getenv("CLIENT_ID")
        self.client_secret = os.getenv("CLIENT_SECRET")
        self.redirect_uri = os.getenv("REDIRECT_URI")
        self.environment = os.getenv("ENVIRONMENT", "sandbox")
        self.base_url = os.getenv("BASE_URL")
        self.realm_id = os.getenv("REALM_ID")
        self.auth_client = AuthClient(
            client_id=self.client_id,
            client_secret=self.client_secret,
            redirect_uri=self.redirect_uri,
            environment=self.environment
        )
        auth_url = self.auth_client.get_authorization_url(scopes=[Scopes.ACCOUNTING])
        print("Open this URL in your browser:", auth_url)
        self.access_token = None
        self.refresh_token = None
        self.token_expiry = None

    def set_tokens(self, access_token, refresh_token, expires_in):
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.token_expiry = time.time() + expires_in - 60

    def refresh_tokens_if_needed(self):
        if time.time() >= (self.token_expiry or 0):
            print("🔁 Refreshing QuickBooks tokens...")
            new_tokens = self.auth_client.refresh(self.refresh_token)
            self.set_tokens(new_tokens["access_token"], new_tokens["refresh_token"], new_tokens["expires_in"])
            print("✅ Tokens refreshed successfully")

    def get_accounts(self):
        """Fetch list of all accounts"""
        self.refresh_tokens_if_needed()
        url = f"{self.base_url}/v3/company/{self.realm_id}/query?query=SELECT * FROM Account"
        headers = {"Authorization": f"Bearer {self.access_token}", "Accept": "application/json"}
        res = requests.get(url, headers=headers)
        res.raise_for_status()
        return res.json().get("QueryResponse", {}).get("Account", [])

    def get_company_info(self):
        """Fetch company information (name, realm ID, country, etc.)"""
        self.refresh_tokens_if_needed()
        url = f"{self.base_url}/v3/company/{self.realm_id}/companyinfo/{self.realm_id}"
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json"
        }

        res = requests.get(url, headers=headers)
        res.raise_for_status()

        company_info = res.json().get("CompanyInfo", {})

        return {
            "CompanyName": company_info.get("CompanyName"),
            "RealmId": self.realm_id,
            "Country": company_info.get("Country"),
            "LegalName": company_info.get("LegalName"),
            "Email": company_info.get("Email", {}).get("Address") if company_info.get("Email") else None
        }

    def get_vendors(self):
        """Fetch all vendors for the company"""
        self.refresh_tokens_if_needed()

        url = f"{self.base_url}/v3/company/{self.realm_id}/query?query=SELECT * FROM Vendor"
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json"
        }

        response = requests.get(url, headers=headers)
        response.raise_for_status()

        # Parse response
        return response.json().get("QueryResponse", {}).get("Vendor", [])

    def get_vendor_by_name(self, name: str):
        """Fetch vendor by DisplayName (case-insensitive)"""
        self.refresh_tokens_if_needed()

        # Get all vendors (you could also paginate if large)
        query = "SELECT DisplayName, Id FROM Vendor"
        url = f"{self.base_url}/v3/company/{self.realm_id}/query?query={query}"

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json"
        }

        response = requests.get(url, headers=headers)
        response.raise_for_status()
        vendors = response.json().get("QueryResponse", {}).get("Vendor", [])

        # Case-insensitive comparison
        for v in vendors:
            if v.get("DisplayName", "").lower() == name.lower():
                return v
        return None

    def get_vendor_by_email(self, email: str):
        """Fetch vendor by email address"""
        self.refresh_tokens_if_needed()

        query = f"SELECT * FROM Vendor WHERE PrimaryEmailAddr.Address = '{email}'"
        url = f"{self.base_url}/v3/company/{self.realm_id}/query?query={query}"

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json"
        }

        response = requests.get(url, headers=headers)
        response.raise_for_status()
        vendors = response.json().get("QueryResponse", {}).get("Vendor", [])
        return vendors[0] if vendors else None

    def get_bills(self):
        """Fetch all bills for the current QuickBooks company (realm_id)."""
        self.refresh_tokens_if_needed()

        url = f"{self.base_url}/v3/company/{self.realm_id}/query"
        query = "SELECT * FROM Bill"
        params = {"query": query}

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json"
        }

        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()

        return response.json().get("QueryResponse", {}).get("Bill", [])




