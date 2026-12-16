import requests
from calculate_common.models.vendor import Vendor
from typing import List

class VendorService:
    """Service to interact with QuickBooks Vendor API"""

    def __init__(self, qb_client):
        self.qb_client = qb_client

    def get_vendors(self):
        """Fetch list of vendors from QuickBooks"""
        self.qb_client.refresh_tokens_if_needed()
        url = f"{self.qb_client.base_url}/v3/company/{self.qb_client.realm_id}/query?query=SELECT * FROM VENDOR"
        headers = {"Authorization": f"Bearer {self.qb_client.access_token}", "Accept": "application/json"}
        res = requests.get(url, headers=headers)
        res.raise_for_status()
        vendor_data = res.json().get("QueryResponse", {}).get("Vendor", [])
        vendors = Vendor.from_quickbooks_response_list(vendor_data)
        return vendors

