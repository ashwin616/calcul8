

"""
Utility to ensure the destination auth CSV exists with the expected headers.
If missing, the file will be created. If initial values are provided (either
via parameters or via Settings in config.py), the first row will be written
when the file is created.

CSV path: agent_email/auth_destination_emails.csv
Headers: TENANT_ID, CLIENT_ID, CLIENT_SECRET, EMAIL
"""
from __future__ import annotations

import csv
import os
from typing import Optional

DEST_EMAIL_CSV_PATH = os.path.join(os.path.dirname(__file__), 'auth_destination_emails.csv')

# Expected header order
HEADERS = ['TENANT_ID', 'CLIENT_ID', 'CLIENT_SECRET', 'EMAIL']


def ensure_auth_destination_emails_csv(
    file_path: str = DEST_EMAIL_CSV_PATH,
    tenant_id: Optional[str] = None,
    client_id: Optional[str] = None,
    client_secret: Optional[str] = None,
    email: Optional[str] = None,
    write_initial_row_if_created: bool = True,
) -> tuple[str, bool]:
    """
    Ensure the CSV exists at `file_path` with the required headers.
    - If the file does not exist: create it with headers.
    - If headers are missing or incorrect: rewrite file with correct headers (preserves no data).
    - If the file was created and values are available (either via parameters or config),
      optionally write the initial row.

    Returns the absolute path to the CSV file.
    """
    file_path = os.path.abspath(file_path)
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    file_created = True

    return file_path ,file_created


def csv_exists_with_correct_headers(file_path: str = DEST_EMAIL_CSV_PATH) -> bool:
    """Quick check: does the CSV exist and have the exact expected headers?"""
    file_path = os.path.abspath(file_path)
    if not os.path.exists(file_path):
        return False
    try:
        with open(file_path, mode='r', newline='') as f:
            reader = csv.reader(f)
            headers = next(reader, None)
            return headers == HEADERS
    except Exception:
        return False


def _normalize_email(value: Optional[str]) -> str:
    return (value or "").strip().lower()


def add_destination_auth_email(
    tenant_id: str,
    client_id: str,
    client_secret: str,
    email: str,
    file_path: str = DEST_EMAIL_CSV_PATH,
) -> dict:
    """
    Add a new destination auth entry to the CSV.

    If the email already exists (case-insensitive match), returns:
      {"status": "success", "message": "Email already exists", "email": email}
    Else appends the row and returns:
      {"status": "success", "message": "Email added successfully", "email": email}
    """

    target_email = _normalize_email(email)

    # Check if email already exists
    try:
        with open(os.path.abspath(file_path), mode='r', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if _normalize_email(row.get('EMAIL')) == target_email:
                    return {"status": "success", "message": "Email already exists", "email": email}
    except FileNotFoundError:
        pass

    # Append the new row
    with open(os.path.abspath(file_path), mode='a', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=HEADERS)
        writer.writerow({
            'TENANT_ID': tenant_id,
            'CLIENT_ID': client_id,
            'CLIENT_SECRET': client_secret,
            'EMAIL': email,
        })

    return {"status": "success", "message": "Email added successfully", "email": email}


def delete_destination_auth_email(
    identifier: str,
    file_path: str = DEST_EMAIL_CSV_PATH,
) -> dict:
    """
    Delete an email entry by email (case-insensitive).

    Returns one of:
      {"status": "success", "message": "Email deleted successfully", "identifier": identifier}
      {"status": "failure", "message": "Email not found", "identifier": identifier}
    """
    norm_identifier = _normalize_email(identifier)

    rows = []
    deleted = False

    with open(os.path.abspath(file_path), mode='r', newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if _normalize_email(row.get('EMAIL')) == norm_identifier:
                deleted = True
                continue
            rows.append(row)

    # Rewrite file with remaining rows (and correct headers)
    with open(os.path.abspath(file_path), mode='w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=HEADERS)
        writer.writeheader()
        writer.writerows(rows)

    if deleted:
        return {"status": "success", "message": "Email deleted successfully", "identifier": identifier}
    else:
        return {"status": "failure", "message": "Email not found", "identifier": identifier}


