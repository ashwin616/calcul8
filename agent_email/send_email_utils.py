from agent_email.models import AttachmentParseResult
from calculate_common.email.email_service import send_email
from jinja2 import FileSystemLoader, Environment
import os
from datetime import datetime

SUPPORTED_FILE_TYPES = {
    "pdf",
    "png",
    "jpeg",
    "heic",
    "heif",
    "jpg"
}


def render_failed_extraction_email(attachments: list[AttachmentParseResult], user_email: str, message_id: str):
    """
    Check the unsupported files
    If unsupported files found then
    Render an HTML email for files that failed extraction.
    """
    unsupported_files = classify_attachments(attachments)
    if len(unsupported_files) > 0:
        base_dir = os.path.dirname(os.path.dirname(__file__))  # this is the parent of agent_email
        template_dir = os.path.join(base_dir, 'calculate_common', 'email', 'templates')
        env = Environment(loader=FileSystemLoader(template_dir))
        template = env.get_template("extraction_failed.html")
        html_body = template.render(
            unsupported_files=unsupported_files,
            message_id=message_id,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        subject: str = f"Extraction Failed for Some Files"
        send_email(subject=subject, body=html_body, body_content_type="HTML", to_email=[user_email])
        return unsupported_files
    return []


def classify_attachments(attachments: list[AttachmentParseResult]):
    """Checks the unsupported file"""
    unsupported = []
    for f in attachments:
        file_type = ""
        if '.' in f.filename:
            file_type = f.filename.split('.')[-1].lower()
        # If not supported, add to list
        if file_type not in SUPPORTED_FILE_TYPES and len(file_type) > 0:
            unsupported.append(f)

    return unsupported
