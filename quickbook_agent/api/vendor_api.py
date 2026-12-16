from fastapi import APIRouter, HTTPException, Query
from typing import List
from quickbook_agent.services.vendor_service import VendorService
from calculate_common.models.vendor import Vendor

router = APIRouter()
vendor_service = None  # Will be initialized in init_router

def init_router(qb_client):
    global vendor_service
    vendor_service = VendorService(qb_client)

@router.get("/", response_model=List[Vendor])
def get_all_vendors():
    """Fetch all accounts from QuickBooks"""
    if vendor_service is None:
        raise HTTPException(status_code=500, detail="Service not initialized")
    return vendor_service.get_vendors()