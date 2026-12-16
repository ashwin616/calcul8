
# Merged Graph Client module: includes single-mailbox GraphClient and multi-mailbox DestinationGraphClient utilities
import time, requests
import csv, os
from typing import Optional, Dict, Any, List, Iterable
from agent_email.config import settings
from agent_email.auth_dest_email_utils import DEST_EMAIL_CSV_PATH
from agent_email.log_utils import logger, timeit
from requests.exceptions import HTTPError

class GraphClient:
    """
    Microsoft Graph client bound to a specific destination user and its own app credentials.

    This mirrors the existing GraphClient interface but is parameterized by:
    - tenant (Directory/Tenant ID)
    - client_id (Application ID)
    - client_secret (Client Secret value)
    - user_email (The user mailbox to operate on)
    - scope (defaults to settings.GRAPH_SCOPE)
    """

    def __init__(
        self,
        tenant: str,
        client_id: str,
        client_secret: str,
        user_email: str,
        scope: Optional[str] = None,
    ) -> None:
        self.tenant = tenant
        self.client_id = client_id
        self.client_secret = client_secret
        self.user_email = user_email
        self.scope = scope or settings.GRAPH_SCOPE
        self._token: Optional[str] = None
        self._token_expires: int = 0

    @timeit("GraphClient._get_token")
    def _get_token(self) -> str:
        now = int(time.time())
        if self._token and now < self._token_expires - 60:
            return self._token
        url = f"https://login.microsoftonline.com/{self.tenant}/oauth2/v2.0/token"
        data = {
            "client_id": self.client_id,
            "scope": self.scope,
            "client_secret": self.client_secret,
            "grant_type": "client_credentials",
        }
        r = requests.post(url, data=data, timeout=15)
        r.raise_for_status()
        resp = r.json()
        self._token = resp.get("access_token")
        self._token_expires = now + int(resp.get("expires_in", 3600))
        return self._token or ""

    def _headers(self) -> Dict[str, str]:
        token = self._get_token()
        return {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    # Mail operations for this user
    @timeit("GraphClient.list_messages")
    def list_messages(self, folder: str = None, top: int = 10) -> List[Dict[str, Any]]:
        folder = folder or getattr(settings, "MAIL_FOLDER", "inbox")
        url = (
            f"https://graph.microsoft.com/v1.0/users/{self.user_email}/mailFolders/{folder}/"
            f"messages?$top={top}&$select=id,subject,body,bodyPreview,isRead,hasAttachments,receivedDateTime,from"
        )
        try:
            r = requests.get(url, headers=self._headers(), timeout=15)
            r.raise_for_status()
            try:
                data = r.json()
            except ValueError:
                logger.error("Invalid JSON response when listing messages for {}", self.user_email)
                return []
            return data.get("value", [])
        except requests.exceptions.HTTPError as e:
            status = getattr(e.response, "status_code", None)
            if status == 404:
                logger.error("Mailbox not found or inaccessible: {}. Please verify the user exists and the app has proper permissions.", self.user_email)
            elif status == 403:
                logger.error("Access forbidden for mailbox {}. Check application permissions/consent.", self.user_email)
            else:
                logger.error("HTTP error listing messages for {}: {}", self.user_email, e)
            raise
        except requests.exceptions.Timeout:
            logger.error("Timeout when listing messages for mailbox {}", self.user_email)
            raise
        except requests.exceptions.RequestException as e:
            logger.error("Network error when listing messages for {}: {}", self.user_email, e)
            raise

    @timeit("GraphClient.get_message")
    def get_message(self, message_id: str) -> Dict[str, Any]:
        url = (
            f"https://graph.microsoft.com/v1.0/users/{self.user_email}/messages/{message_id}"
            "?$select=id,subject,body,bodyPreview,isRead,hasAttachments,receivedDateTime,from"
        )
        r = requests.get(url, headers=self._headers(), timeout=15)
        r.raise_for_status()
        return r.json()

    @timeit("GraphClient.download_attachment")
    def download_attachment(self, message_id: str, attachment_id: str) -> bytes:
        url = (
            f"https://graph.microsoft.com/v1.0/users/{self.user_email}/messages/{message_id}/"
            f"attachments/{attachment_id}/$value"
        )
        r = requests.get(url, headers=self._headers(), timeout=30)
        r.raise_for_status()
        return r.content

    @timeit("GraphClient.mark_as_read")
    def mark_as_read(self, message_id: str) -> None:
        url = f"https://graph.microsoft.com/v1.0/users/{self.user_email}/messages/{message_id}"
        r = requests.patch(url, json={"isRead": True}, headers=self._headers(), timeout=10)
        r.raise_for_status()

    @timeit("GraphClient.send_mail")
    def send_mail(
            self,
            subject: Optional[str] = None,
            body: Optional[str] = None,
            body_content_type:str=None,
            to_email: Optional[List[str]] = None,
            cc_email: Optional[List[str]] = None,
            bcc_email: Optional[List[str]] = None,
            attachments:list[dict] | None = None,
    ) -> None:
        """Send an email (optionally with CC, BCC, and Base64 attachment)."""
        # Defaults if missing
        subject = subject or "No Subject"
        body = body or "This is an automated message."
        user_email = self.user_email
        to_email = to_email or []

        if not to_email:
            raise ValueError("At least one recipient (to_email) is required.")

        url = f"https://graph.microsoft.com/v1.0/users/{user_email}/sendMail"

        # Base message
        message: Dict[str, Any] = {
            "message": {
                "subject": subject,
                "body": {"contentType": body_content_type or "Text", "content": body},
                "toRecipients": [{"emailAddress": {"address": addr}} for addr in to_email],
            },
            "saveToSentItems": True,
        }

        # Add CC recipients
        if cc_email:
            message["message"]["ccRecipients"] = [
                {"emailAddress": {"address": addr}} for addr in cc_email
            ]

        # Add BCC recipients
        if bcc_email:
            message["message"]["bccRecipients"] = [
                {"emailAddress": {"address": addr}} for addr in bcc_email
            ]

        # Add attachment if both name and base64 provided
        if attachments:
            message["message"]["attachments"] = attachments

        # Send email
        try:
            response = requests.post(url, json=message, headers=self._headers(), timeout=30)
            response.raise_for_status()
        except HTTPError as http_err:
            logger.error(f"HTTP error occurred while sending email: {http_err}")


def _normalize_email(value: Optional[str]) -> str:
    return (value or "").strip().lower()


def load_destination_rows(file_path: str = DEST_EMAIL_CSV_PATH) -> List[Dict[str, str]]:
    """
    Load all destination credentials from the CSV. Ensures file/headers exist first.

    Returns a list of dicts with keys matching HEADERS.
    Empty or malformed rows are skipped.
    """
    rows: List[Dict[str, str]] = []
    abspath = os.path.abspath(file_path)
    if not os.path.exists(abspath):
        return rows
    with open(abspath, mode="r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row:
                continue
            # require the 4 core fields
            if not (row.get("TENANT_ID") and row.get("CLIENT_ID") and row.get("CLIENT_SECRET") and row.get("EMAIL")):
                continue
            rows.append({
                "TENANT_ID": row["TENANT_ID"].strip(),
                "CLIENT_ID": row["CLIENT_ID"].strip(),
                "CLIENT_SECRET": row["CLIENT_SECRET"].strip(),
                "EMAIL": row["EMAIL"].strip(),
            })
    return rows


def create_clients_from_csv(file_path: str = DEST_EMAIL_CSV_PATH) -> List[GraphClient]:
    """
    Create a DestinationGraphClient for each row present in the destination CSV.
    """
    clients: List[GraphClient] = []
    for row in load_destination_rows(file_path=file_path):
        clients.append(
            GraphClient(
                tenant=row["TENANT_ID"],
                client_id=row["CLIENT_ID"],
                client_secret=row["CLIENT_SECRET"],
                user_email=row["EMAIL"],
            )
        )
    return clients


def iter_clients(file_path: str = DEST_EMAIL_CSV_PATH) -> Iterable[GraphClient]:
    """A generator version of create_clients_from_csv."""
    for row in load_destination_rows(file_path=file_path):
        yield GraphClient(
            tenant=row["TENANT_ID"],
            client_id=row["CLIENT_ID"],
            client_secret=row["CLIENT_SECRET"],
            user_email=row["EMAIL"],
        )


def list_destination_emails(file_path: str = DEST_EMAIL_CSV_PATH) -> List[str]:
    """Return a list of configured destination email addresses (lowercased)."""
    return sorted({_normalize_email(r.get("EMAIL")) for r in load_destination_rows(file_path=file_path) if r.get("EMAIL")})
