from fastapi import FastAPI, Request, Query, HTTPException
from qb_client import QuickBooksClient
from api import accounts_api
from quickbook_agent.api import vendor_api

app = FastAPI(title="QuickBooks Sync Service")
qb_client = QuickBooksClient()

accounts_api.init_router(qb_client)
vendor_api.init_router(qb_client)

app.include_router(accounts_api.router, prefix="/api/accounts", tags=["Accounts"])
app.include_router(vendor_api.router, prefix="/api/vendors", tags=["Vendors"])



@app.on_event("startup")
async def startup_event():
    print("🚀 Starting QuickBooks sync service...")
    # Initial sync


    #accounts = qb_client.get_accounts()
    #print(f"✅ Loaded {len(accounts)} accounts from QuickBooks")

@app.get("/callback")
async def quickbooks_callback(request: Request):
    """OAuth callback handler"""
    params = dict(request.query_params)
    code = params.get("code")
    realm_id = params.get("realmId")

    token_response = qb_client.auth_client.get_bearer_token(code, realm_id=realm_id)
    qb_client.set_tokens(
        qb_client.auth_client.access_token,
        qb_client.auth_client.refresh_token,
        qb_client.auth_client.expires_in
    )

    qb_client.realm_id = realm_id
    return {"status": "connected", "realmId": realm_id}


'''
@app.get("/accounts")
async def get_accounts():
    """Return latest accounts"""
    return qb_client.get_accounts()

@app.get("/companyInfo")
async def get_company_info():
    """Return latest accounts"""
    return qb_client.get_company_info()

@app.get("/getAllVendors")
async def get_all_vendors():
    """Return latest accounts"""
    return qb_client.get_vendors()

@app.get("/getVendorByName")
async def get_vendor_by_name(vendor_name: str = Query(..., description="Name of the vendor to search")):
    """Return vendor details by name (case-insensitive)"""
    try:
        result = qb_client.get_vendor_by_name(vendor_name)
        if not result:
            raise HTTPException(status_code=404, detail=f"Vendor '{vendor_name}' not found")
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/getAllBills")
async def get_all_bills():
    """Return latest accounts"""
    return qb_client.get_bills()




@app.post("/callback")
async def quickbooks_callback(request: Request):
    """OAuth callback handler"""
    params = dict(request.query_params)
    code = params.get("code")
    realm_id = params.get("realmId")

    token_response = qb_client.auth_client.get_bearer_token(code, realm_id=realm_id)
    qb_client.set_tokens(
        token_response["access_token"],
        token_response["refresh_token"],
        token_response["expires_in"]
    )
    return {"status": "connected", "realmId": realm_id}

@app.post("/webhook")
async def quickbooks_webhook(request: Request):
    """Handle QuickBooks change notifications (Account updates)"""
    data = await request.json()
    print("📩 Webhook event received:", data)
    # Example handling
    for event in data.get("eventNotifications", []):
        for entity in event.get("dataChangeEvent", {}).get("entities", []):
            if entity["name"] == "Account":
                print(f"🧾 Account {entity['operation']} detected: {entity['id']}")
    return {"status": "received"}
'''
