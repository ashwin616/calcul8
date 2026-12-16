from pydantic import BaseModel
from typing import Optional, List
from vendor import Vendor
from account import Account

class LineItem(BaseModel):
    description: Optional[str]
    amount: float
    account: Optional[Account]  # Each line item can reference an account

class Bill(BaseModel):
    id: str
    vendor: Vendor  # Bill belongs to a vendor
    total_amount: float
    due_date: Optional[str]
    bill_number: Optional[str]
    lines: Optional[List[LineItem]] = []