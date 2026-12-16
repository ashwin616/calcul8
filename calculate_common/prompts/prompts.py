INTENT_DETECTION_PROMPT = """
You are an expert assistant. Extract the user's intent from the following message.

Message:
{message}

If the user is asking about paying bills, vendors, invoices, accounts, or any QuickBooks-related action,
map it to one of the following intents:

- PAY_BILL
- QUERY_BILL
- GET_VENDOR_DETAILS
- CREATE_VENDOR
- GET_ACCOUNTS
- UNKNOWN

Return a JSON with:
{{
  "intent": "...",
  "confidence": 0-1.0,
  "entities": {{}}
}}
"""

ENTITY_EXTRACTION_PROMPT = """
You are a financial data extraction assistant.
Based on the user's message and identified intent '{intent}', extract the relevant details.

Message:
{message}

Return ONLY JSON with fields like:
- vendor
- invoice_number
- due_date
- amount
- account_type
"""
