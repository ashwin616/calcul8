from pydantic import BaseModel
from typing import Optional, List, Dict

class IntentResult(BaseModel):
    intent: str
    data: Optional[Dict] = None
    error: Optional[str] = None

class OrchestratorResponse(BaseModel):
    status: str
    results: List[IntentResult]