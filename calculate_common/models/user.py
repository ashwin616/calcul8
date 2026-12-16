from pydantic import BaseModel
from typing import Optional

class UserMessage(BaseModel):
    realmid: str
    message: str