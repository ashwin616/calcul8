from fastapi import APIRouter, HTTPException, Query
from typing import List

from calculate_common.models.account import Account
from quickbook_agent.services.account_service import AccountService


router = APIRouter()
account_service = None  # Will be initialized in init_router

def init_router(qb_client):
    global account_service
    account_service = AccountService(qb_client)

@router.get("/", response_model=List[Account])
def get_all_accounts():
    """Fetch all accounts from QuickBooks"""
    if account_service is None:
        raise HTTPException(status_code=500, detail="Service not initialized")
    return account_service.get_accounts()