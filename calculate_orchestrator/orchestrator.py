from fastapi import FastAPI, HTTPException
from calculate_common.models.user import UserMessage
from calculate_common.models.intent import IntentResult, OrchestratorResponse
from llm_intent_detector import LLMIntentDetector
from intent_router import IntentRouter

app = FastAPI(title="AI Orchestrator for QuickBooks Automation")

@app.post("/orchestrator", response_model=OrchestratorResponse)
async def orchestrate_user_request(user_msg: UserMessage):

    # Combine subject, body, and pdf content
    full_message = user_msg.message
    realmid = user_msg.realmid

    try:
        llmIntentDetector = LLMIntentDetector()
        llmIntent = llmIntentDetector.detect(user_msg.message)
        intentRouter = IntentRouter()
        result = intentRouter.handle_intents(llmIntent, {"realmid": user_msg.realmid})
        response_obj = OrchestratorResponse(**result)

        return response_obj

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
