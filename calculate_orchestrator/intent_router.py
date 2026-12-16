from typing import Callable, Dict, List
from langgraph_flows.vendow_flow import list_vendors, run_vendor_flow

class IntentRouter:
    def __init__(self):
        self.intent_map = {
            "list_vendors": self.handle_list_vendors,
            "add_vendor": self.handle_add_vendor,
            # add more intents here...
        }

    def handle_list_vendors(self, context: dict):
        context["action"] = "list"
        return run_vendor_flow(context)

    def handle_add_vendor(self, context: dict):
        return run_vendor_flow({"action": "add", "vendor_name": context.get("vendor_name")})

    def handle_intents(self, intents: List[str], context: dict):
        response_list = []

        for intent in intents:
            handler = self.intent_map.get(intent)

            if handler:
                try:
                    data = handler(context)  # may return vendors, accounts, bills etc.
                    response_list.append({
                        "intent": intent,
                        "data": data,
                        "error": None
                    })
                except Exception as e:
                    response_list.append({
                        "intent": intent,
                        "data": None,
                        "error": str(e)
                    })
            else:
                response_list.append({
                    "intent": intent,
                    "data": None,
                    "error": f"Handler not implemented for {intent}"
                })

        return {
            "status": "success",
            "results": response_list
        }

