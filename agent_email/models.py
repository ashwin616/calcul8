from __future__ import annotations
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from pydantic import ConfigDict


class AttachmentParseResult(BaseModel):
    filename: str
    text: str
    type: str


class MessageProcessingResult(BaseModel):
    message_id: str
    subject: Optional[str] = None
    body: str
    # Use alias "from" to mirror Microsoft Graph payload, expose field name as from_
    from_: Optional[Dict[str, Any]] = Field(None, alias="from")
    mailbox: str # receiver's email

    attachments: List[AttachmentParseResult] = Field(default_factory=list)

    attachment_text: Optional[str] = None

    # For Pydantic v2, enable population by field name, and allow arbitrary types
    if ConfigDict is not None:  # type: ignore
        model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)


class OcrResult(BaseModel):
    text: str
    warnings: Optional[List[str]] = None
