import base64
import mimetypes
import os
from typing import Optional
from pathlib import Path
from agent_email.graph_client import GraphClient
import time
from typing import Optional, Union
from agent_email.log_utils import logger
from calculate_common.config import settings


SENDER = {
    "TENANT_ID": os.getenv("SENDER_TENANT_ID", settings.MS_TENANT_ID),
    "CLIENT_ID": os.getenv("SENDER_CLIENT_ID", settings.MS_CLIENT_ID),
    "CLIENT_SECRET": os.getenv("SENDER_CLIENT_SECRET", settings.MS_CLIENT_SECRET),
    "EMAIL": os.getenv("SENDER_EMAIL", ""),
}

def prepare_attachments(directory: Path) -> list[dict]:
    """Convert files in directory to Graph API compatible attachments."""
    attachments = []
    if not directory.exists() or not directory.is_dir():
        print(f"Directory does not exist: {directory.resolve()}")
        return attachments

    file_list = list(directory.glob("*"))
    if not file_list:
        print(f"No files found in {directory.resolve()}")
        return attachments

    for file_path in file_list:
        if file_path.is_file():
            content_type, _ = mimetypes.guess_type(file_path)
            content_type = content_type or "application/octet-stream"
            with open(file_path, "rb") as f:
                attachments.append({
                    "@odata.type": "#microsoft.graph.fileAttachment",
                    "name": file_path.name,
                    "contentType": content_type,
                    "contentBytes": base64.b64encode(f.read()).decode("utf-8")
                })
    return attachments

def poll_for_message(client: GraphClient, subject: str, folder: str, retries: int = 10, delay: int = 3):
    """Poll folder for message with specific subject."""
    for _ in range(retries):
        messages = client.list_messages(folder=folder, top=10)
        msg = next((m for m in messages if subject in m.get("subject", "")), None)
        if msg:
            return msg
        time.sleep(delay)
    return None

def send_email(
        subject: Optional[str] = None,
        body: Optional[str] = None,
        body_content_type: Optional[str] = None,
        to_email: Optional[list[str]] = None,
        cc_email: Optional[list[str]] = None,
        bcc_email: Optional[list[str]] = None,
        attachments: Union[Path, list[dict], None] = None,
):
    """ Method to send the email to the specified recipient """
    if not to_email:
        logger.info("No recipient found.")
        return
    # Taking by default system sender
    sender = GraphClient(
        SENDER["TENANT_ID"],
        SENDER["CLIENT_ID"],
        SENDER["CLIENT_SECRET"],
        SENDER["EMAIL"]
    )
    attachments_list: list[dict] = []
    if isinstance(attachments, list):
        attachments_list = attachments
    elif isinstance(attachments, Path):
        attachments_list = prepare_attachments(attachments)
    # if attachments is None, attachments_list stays empty
    sender.send_mail(
        subject=subject,
        body=body,
        body_content_type=body_content_type,
        to_email=to_email,
        cc_email=cc_email,
        bcc_email=bcc_email,
        attachments=attachments_list
    )
    logger.info(f'Email sent to {to_email} recipients')


