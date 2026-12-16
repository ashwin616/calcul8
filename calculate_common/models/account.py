from pydantic import BaseModel, Field
from typing import Optional

class CurrencyRef(BaseModel):
    name: Optional[str] = Field(None, alias="name")
    value: Optional[str] = Field(None, alias="value")


class MetaData(BaseModel):
    create_time: Optional[str] = Field(None, alias="CreateTime")
    last_updated_time: Optional[str] = Field(None, alias="LastUpdatedTime")


class Account(BaseModel):
    id: str = Field(..., alias="Id")
    name: str = Field(..., alias="Name")
    account_type: Optional[str] = Field(None, alias="AccountType")
    account_sub_type: Optional[str] = Field(None, alias="AccountSubType")
    active: Optional[bool] = Field(None, alias="Active")
    classification: Optional[str] = Field(None, alias="Classification")
    currency_ref: Optional[CurrencyRef] = Field(None, alias="CurrencyRef")
    current_balance: Optional[float] = Field(None, alias="CurrentBalance")
    current_balance_with_sub_accounts: Optional[float] = Field(None, alias="CurrentBalanceWithSubAccounts")
    fully_qualified_name: Optional[str] = Field(None, alias="FullyQualifiedName")
    meta_data: Optional[MetaData] = Field(None, alias="MetaData")
    sub_account: Optional[bool] = Field(None, alias="SubAccount")
    sync_token: Optional[str] = Field(None, alias="SyncToken")
    domain: Optional[str] = Field(None, alias="domain")
    sparse: Optional[bool] = Field(None, alias="sparse")