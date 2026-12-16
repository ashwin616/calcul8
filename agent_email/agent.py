import os, re, requests, html
from typing import List, Dict, Any, Optional

from graph_client import iter_clients
from doc_utils import ocr_bytes
from langgraph_client import LangGraphClient
from config import settings
from models import AttachmentParseResult, MessageProcessingResult
from log_utils import logger, timeit
from send_email_utils import render_failed_extraction_email


class AgentForEmail:
    def __init__(self):
        self.llm = LangGraphClient()
        prompt_path = os.path.join(os.path.dirname(__file__), '..', 'prompts', 'invoice_prompt.txt')
        try:
            with open(prompt_path, 'r', encoding='utf-8') as f:
                self.prompt_template = f.read()
        except Exception:
            self.prompt_template = "{{subject}}\n{{body}}\n{{attachment_text}}"

    def _clean_html(self, html: str) -> str:
        if not html:
            return html
        return re.sub(r'<[^>]+>', '', html)

    def preclean_html(self, html_text: str) -> str:
        if not html_text:
            return ""

        # Remove scripts, styles, and comments
        html_text = re.sub(r'<(script|style).*?>.*?</\1>', '', html_text, flags=re.DOTALL | re.IGNORECASE)
        html_text = re.sub(r'<!--.*?-->', '', html_text, flags=re.DOTALL)

        # Replace <br> and </p> with newlines for readability
        html_text = re.sub(r'<br\s*/?>', '\n', html_text, flags=re.IGNORECASE)
        html_text = re.sub(r'</p\s*>', '\n', html_text, flags=re.IGNORECASE)

        # Remove remaining HTML tags
        text = re.sub(r'<[^>]+>', '', html_text)

        # Decode HTML entities (e.g., &nbsp; → space)
        text = html.unescape(text)

        # Normalize whitespace
        text = re.sub(r'\n+', '\n', text)
        text = re.sub(r'[ \t]+', ' ', text)
        return text.strip()

    def clean_email_body(self, raw_html: str):
        # Step 1: Fast pre-cleaning
        precleaned = self.preclean_html(raw_html)

        # Step 2: Semantic cleanup via LLM
        return self.llm.clean_email_body(precleaned)

    @timeit("process_attachments")
    def process_attachments(self, client, message: Dict[str, Any], attachments_meta: Dict[str, Any]) -> List[
        AttachmentParseResult]:
        """Extract and parse valid PDF/image attachments and return structured results."""
        parsed: List[AttachmentParseResult] = []
        for a in attachments_meta.get('value', []):
            name = a.get('name', '')

            file_type_hint = a.get('@odata.mediaContentType', '') or a.get('contentType', '')
            content = client.download_attachment(message['id'], a['id'])

            text, kind = ocr_bytes(
                content,
                content_type=file_type_hint,
                filename=name,
                region="us-east-1",
            )

            if not text:
                logger.error('Failed to extract attachment: {}', name)
            else:
                logger.info("Extracted text from {}", name)

            parsed.append(AttachmentParseResult(filename=name, text=text, type=kind))

        return parsed

    @timeit("_process_single_message")
    def _process_single_message(self, client, m: Dict[str, Any]) -> Optional[MessageProcessingResult]:
        if m.get('isRead'):
            return None

        sender_email = (
            m.get("from", {}).get("emailAddress", {}).get("address", "").lower()
        )
        if sender_email == "Jane@calcul8.com".lower():  # TODO : Will remove the hard coded email but for now i am taking sender for system generated as jane
            logger.info(f"Skipping email sent by system: {sender_email}")
            return None
        msg = m
        body_content_type = msg.get('body', {}).get('contentType')
        body = msg.get('body', {}).get('content') or ''
        if body_content_type and body_content_type.lower() == 'html':
            body = self.clean_email_body(body)

        # Get attachments metadata for this mailbox
        attachments_url = (
            f"https://graph.microsoft.com/v1.0/users/{client.user_email}/messages/{m['id']}/attachments"
        )
        resp = requests.get(attachments_url, headers=client._headers(), timeout=15)
        resp.raise_for_status()
        attachments_meta = resp.json()
        parsed_attachments = self.process_attachments(client, msg, attachments_meta)
        result = MessageProcessingResult(
            message_id=m['id'],
            subject=msg.get('subject'),
            body=body,
            from_=msg.get('from'),
            mailbox=client.user_email,
            attachments=parsed_attachments
        )
        render_failed_extraction_email(result.attachments, client.user_email, result.message_id)
        if not parsed_attachments:
            logger.info('No valid PDF attachments for message {}', m['id'])
            try:
                client.mark_as_read(m['id'])
                logger.info("{}", result)
            except Exception as e:
                logger.error("Failed to mark message {} as read: {}", m['id'], e)
            return None

        attachment_text = '\n\n'.join(p.text for p in parsed_attachments)

        result.attachment_text = attachment_text

        try:
            client.mark_as_read(m['id'])
        except Exception as e:
            logger.error("Failed to mark message {} as read: {}", m['id'], e)

        return result

    def process_unread_emails(self, max_messages: int = 10) -> List[MessageProcessingResult]:
        results: List[MessageProcessingResult] = []
        # Iterate over all configured destination clients (one per mailbox)
        for client in iter_clients():
            try:
                messages = client.list_messages(folder=settings.MAIL_FOLDER, top=max_messages)
            except Exception as e:
                logger.exception("Failed to list messages for mailbox {}: {}", getattr(client, 'user_email', '?'), e)
                continue
            for m in messages:
                try:
                    result = self._process_single_message(client, m)
                    if result:
                        results.append(result)
                except Exception as e:
                    logger.exception('Processing error for message {}: {}', m.get('id'), e)

        return results
