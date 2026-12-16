from langgraph.graph import StateGraph, END
from pydantic import BaseModel

# Define the state
class VendorState(BaseModel):
    action: str
    vendor_name: str = None
    realmid: str
    result: dict = None

def decide_vendor_action(state: VendorState) -> VendorState:
    return state

def list_vendors(state: VendorState):
    print("Listing all vendors...")
    state.result = {"vendors": ["Vendor A", "Vendor B", "Vendor C"]}
    return state

vendor_flow = StateGraph(VendorState)
vendor_flow.add_node("decide", decide_vendor_action)
vendor_flow.add_node("list_vendors", list_vendors)

vendor_flow.set_entry_point("decide")

vendor_flow.add_conditional_edges(
    "decide",
    lambda state: state.action,
    {
        "list": "list_vendors",
        END: END
    }
)

vendor_flow.add_edge("list_vendors", END)

compiled_vendor_flow = vendor_flow.compile()

def run_vendor_flow(context: dict):

    state = VendorState(
        action=context.get("action"),
        realmid=context.get("realmid")
    )
    final_state = compiled_vendor_flow.invoke(state)
    return final_state["result"]
