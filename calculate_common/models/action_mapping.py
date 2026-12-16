from pydantic import BaseModel
from typing import Optional

class ActionMapping(BaseModel):
    action: str               # e.g., "PAY_BILL"
    api_endpoint: str         # e.g., "/api/bills/pay"