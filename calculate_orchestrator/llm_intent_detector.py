# llm_intent_detector.py
from typing import Dict, List
from calculate_common.llm_client.llm_client import LlmClient
import json


class LLMIntentDetector:
    def __init__(self):
        self.llm = LlmClient()

    def detect(self, message: str) -> List[str]:
        prompt = f"""
        You are a senior QuickBooks Online expert agent.

        Your job:
        1. Read and understand the user message.
        2. Identify all actions the user wants to perform in QuickBooks (there may be one or multiple).
        3. Return only the list of intents in JSON format. Do not include reasoning or extra text.
        
        User Message:
        "{message}"
        
        Valid Intents (choose one or more based on user request):
        
        Bills & Payments
        - create_bill
        - pay_bill
        - list_bills
        - delete_bill
        
        Invoices & Customers
        - create_invoice
        - send_invoice
        - list_invoices
        - receive_payment
        - create_customer
        - list_customers
        - delete_invoice
        
        Vendors
        - add_vendor
        - list_vendors
        - update_vendor
        - delete_vendor
        
        Accounts & Banking
        - get_chart_of_accounts
        - get_account_balance
        - list_bank_transactions
        - reconcile_account
        
        Reports & Financials
        - get_profit_and_loss
        - get_balance_sheet
        - get_cash_flow_statement
        - get_sales_by_customer
        - get_expense_report
        
        Products & Services (Items)
        - create_item
        - list_items
        - update_item
        
        Employees & Payroll
        - list_employees
        - create_employee
        
        Company & Settings
        - get_company_info
        - update_company_info
        
        If multiple tasks are requested (e.g., “Pay the bill and show me account balances”), return multiple intents.
        
        Return strictly in JSON format:
        {{
          "intents": ["intent_1", "intent_2", ...]
        }}

        """
        response = self.llm.call_llm(prompt)
        data = json.loads(response)
        return data.get("intents", [])
