from pydantic import BaseModel
from typing import Optional, Dict, Any, List


class CurrencyRef(BaseModel):
    name: Optional[str] = None
    value: str

class MetaData(BaseModel):
    CreateTime: str
    LastUpdatedTime: str


class EmailAddr(BaseModel):
    Address: str

class Phone(BaseModel):
    FreeFormNumber: str

class WebAddr(BaseModel):
    URI: Optional[str]

class Vendor(BaseModel):
    Id: str
    DisplayName: str
    CompanyName: Optional[str] = None
    PrintOnCheckName: Optional[str] = None
    Active: bool
    Balance: float
    CurrencyRef: CurrencyRef
    Vendor1099: bool
    SyncToken: Optional[str] = None
    V4IDPseudonym: Optional[str] = None
    domain: Optional[str] = None
    sparse: Optional[bool] = None
    MetaData: Optional[Dict[str, Any]] = None
    PrimaryEmailAddr: Optional[EmailAddr] = None
    PrimaryPhone: Optional[Phone] = None
    PrimaryAddr: Optional[Dict[str, Any]] = None
    TaxIdentifier: Optional[str] = None
    WebAddr: Optional[WebAddr]
    Notes: Optional[str] = None

    @classmethod
    def from_quickbooks_response(cls, qb: dict):
        """
        Convert QuickBooks Vendor JSON response to Vendor model.
        """
        return cls(
            Id=qb.get("Id"),
            DisplayName=qb.get("DisplayName"),
            CompanyName=qb.get("CompanyName"),
            PrintOnCheckName=qb.get("PrintOnCheckName"),
            Active=qb.get("Active", True),
            Balance=qb.get("Balance", 0.0),
            CurrencyRef=CurrencyRef(
                name=qb.get("CurrencyRef", {}).get("name"),
                value=qb.get("CurrencyRef", {}).get("value", "USD")
            ),
            Vendor1099=qb.get("Vendor1099", False),
            SyncToken=qb.get("SyncToken"),
            V4IDPseudonym=qb.get("V4IDPseudonym"),
            domain=qb.get("domain"),
            sparse=qb.get("sparse"),
            MetaData=qb.get("MetaData"),
            PrimaryEmailAddr=EmailAddr(Address=qb["PrimaryEmailAddr"]["Address"])
            if qb.get("PrimaryEmailAddr") else None,
            PrimaryPhone=Phone(FreeFormNumber=qb["PrimaryPhone"]["FreeFormNumber"])
            if qb.get("PrimaryPhone") else None,
            PrimaryAddr=qb.get("PrimaryAddr"),
            TaxIdentifier=qb.get("TaxIdentifier"),
            WebAddr=WebAddr(URI=qb["WebAddr"]["URI"]) if qb.get("WebAddr") else None,
            Notes=qb.get("Notes")
        )

    @classmethod
    def from_quickbooks_response_list(cls, qb_list: List[dict]) -> List["Vendor"]:
        """
        Convert a list of QuickBooks Vendor JSON responses to a list of Vendor models.
        """
        return [cls.from_quickbooks_response(v) for v in qb_list]


