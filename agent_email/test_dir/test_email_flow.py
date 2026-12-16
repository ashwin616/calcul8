import base64
import os
import time
import uuid
from pathlib import Path
import mimetypes
import pytest
from calculate_common.email.email_service import prepare_attachments,poll_for_message
from calculate_common.config import settings
from ..graph_client import GraphClient

# ------------------- Test Mailboxes -------------------
SENDER = {
    "TENANT_ID": os.getenv("TEST_SENDER_TENANT_ID", ""),
    "CLIENT_ID": os.getenv("TEST_SENDER_CLIENT_ID", ""),
    "CLIENT_SECRET": os.getenv("TEST_SENDER_CLIENT_SECRET", ""),
    "EMAIL": os.getenv("TEST_SENDER_EMAIL", ""),
}

RECEIVER = {
    "TENANT_ID": os.getenv("TEST_RECEIVER_TENANT_ID", ""),
    "CLIENT_ID": os.getenv("TEST_RECEIVER_CLIENT_ID", ""),
    "CLIENT_SECRET": os.getenv("TEST_RECEIVER_CLIENT_SECRET", ""),
    "EMAIL": os.getenv("TEST_RECEIVER_EMAIL", ""),
}


# ------------------- Test Function -------------------
@pytest.mark.integration
def test_send_and_receive_email():
    start_time = time.time()
    unique_id = str(uuid.uuid4())[:8]
    subject = f"Test Mail ID {unique_id}"
    body = f"Automated test message — ID {unique_id}"\

    sender = GraphClient(SENDER["TENANT_ID"], SENDER["CLIENT_ID"], SENDER["CLIENT_SECRET"], SENDER["EMAIL"])
    receiver = GraphClient(RECEIVER["TENANT_ID"], RECEIVER["CLIENT_ID"], RECEIVER["CLIENT_SECRET"], RECEIVER["EMAIL"])

    # Prepare attachments
    attachments = prepare_attachments(Path("agent_email/test_dir/attachments"))

    # Step 1: Send email
    print(f"Sending email: {subject}")
    sender.send_mail(subject,body,to_email=[RECEIVER["EMAIL"]],attachments=attachments)
    elapsed_send = round(time.time() - start_time, 2)
    print(
        f"From: {SENDER['EMAIL']} | To: {RECEIVER['EMAIL']} | Subject: {subject} | "
        f"Body: {body} | Total Attachments : {len(attachments)} | Attachments: {[a['name'] for a in attachments]} | Duration: {elapsed_send}s"
    )

    # Step 2: Verify receiver inbox
    inbox_folder = getattr(settings, "INBOX_MAIL_FOLDER", "Inbox")
    found_in_inbox = poll_for_message(receiver, subject, inbox_folder)
    assert found_in_inbox, f"Email not found in {RECEIVER['EMAIL']}'s Inbox."
    print(f"Received by {RECEIVER['EMAIL']} at {found_in_inbox['receivedDateTime']}")

    # Step 3: Verify sender sent items
    sent_folder = getattr(settings, "SENT_MAIL_FOLDER", "SentItems")
    found_in_sent = poll_for_message(sender, subject, sent_folder, retries=5)
    assert found_in_sent, f"Email not found in {SENDER['EMAIL']}'s Sent Items."
    print(f"Confirmed in {SENDER['EMAIL']}'s Sent Items")

    total_elapsed = round(time.time() - start_time, 2)
    print(f"Test passed in {total_elapsed}s")
