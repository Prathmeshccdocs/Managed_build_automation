"""
Email sending using Gmail API with OAuth token credentials.

Uses token.json file for OAuth authentication (same as Phase CRM).
"""
import base64
import json
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from pathlib import Path

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)

# Gmail API scopes
SCOPES = ['https://www.googleapis.com/auth/gmail.send']


def load_oauth_credentials(token_file: str) -> Credentials:
    """
    Load OAuth credentials from token.json file.
    
    Args:
        token_file: Path to token.json file
        
    Returns:
        OAuth credentials object
    """
    token_path = Path(token_file)
    if not token_path.exists():
        raise FileNotFoundError(f"Token file not found: {token_file}")
    
    logger.debug(f"Loading OAuth token from: {token_file}")
    
    with open(token_path, 'r') as f:
        token_data = json.load(f)
    
    credentials = Credentials(
        token=token_data.get('token'),
        refresh_token=token_data.get('refresh_token'),
        token_uri=token_data.get('token_uri', 'https://oauth2.googleapis.com/token'),
        client_id=token_data.get('client_id'),
        client_secret=token_data.get('client_secret'),
        scopes=token_data.get('scopes', SCOPES)
    )
    
    # Refresh token if expired
    if credentials.expired and credentials.refresh_token:
        logger.debug("Token expired, refreshing...")
        credentials.refresh(Request())
        
        # Save refreshed token back to file
        token_data['token'] = credentials.token
        if credentials.expiry:
            token_data['expiry'] = credentials.expiry.isoformat()
        
        with open(token_path, 'w') as f:
            json.dump(token_data, f, indent=2)
        
        logger.debug("Token refreshed and saved")
    
    return credentials


def get_gmail_service(token_file: str):
    """
    Create Gmail API service with OAuth credentials.
    
    Args:
        token_file: Path to token.json file
        
    Returns:
        Gmail API service instance
    """
    credentials = load_oauth_credentials(token_file)
    service = build('gmail', 'v1', credentials=credentials)
    logger.debug("Gmail API service initialized with OAuth credentials")
    
    return service


def create_message(
    sender: str,
    to: str,
    subject: str,
    body_text: str,
    body_html: Optional[str] = None
) -> dict:
    """
    Create a message for an email.
    
    Args:
        sender: Sender email address
        to: Recipient email address
        subject: Email subject
        body_text: Plain text body
        body_html: HTML body (optional)
        
    Returns:
        Message dictionary ready to send
    """
    message = MIMEMultipart('alternative')
    message['to'] = to
    message['from'] = sender
    message['subject'] = subject
    
    # Add plain text part
    part1 = MIMEText(body_text, 'plain')
    message.attach(part1)
    
    # Add HTML part if provided
    if body_html:
        part2 = MIMEText(body_html, 'html')
        message.attach(part2)
    
    # Encode message
    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
    
    return {'raw': raw_message}


def send_email(
    token_file: str,
    sender_email: str,
    recipient_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str] = None,
    dry_run: bool = False
) -> bool:
    """
    Send an email using Gmail API with OAuth credentials.
    
    Args:
        token_file: Path to token.json file (OAuth credentials)
        sender_email: Email address to send from
        recipient_email: Recipient email address
        subject: Email subject
        body_text: Plain text body
        body_html: HTML body (optional)
        dry_run: If True, skip actual sending
        
    Returns:
        True if successful, False otherwise
    """
    logger.info("=" * 60)
    logger.info("Sending Welcome Email")
    logger.info("=" * 60)
    logger.info(f"To: {recipient_email}")
    logger.info(f"From: {sender_email}")
    logger.info(f"Subject: {subject}")
    
    print("\n" + "=" * 80, flush=True)
    print("Sending Welcome Email", flush=True)
    print("=" * 80, flush=True)
    print(f"To: {recipient_email}", flush=True)
    print(f"From: {sender_email}", flush=True)
    print(f"Subject: {subject}", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would send email to {recipient_email}")
        print(f"[DRY RUN] Would send email", flush=True)
        return True
    
    try:
        # Get Gmail service with OAuth
        service = get_gmail_service(token_file)
        
        # Create message
        message = create_message(
            sender=sender_email,
            to=recipient_email,
            subject=subject,
            body_text=body_text,
            body_html=body_html
        )
        
        # Send message
        logger.debug("Sending email via Gmail API")
        print("Sending email...", flush=True)
        
        sent_message = service.users().messages().send(
            userId='me',
            body=message
        ).execute()
        
        message_id = sent_message.get('id')
        logger.info(f"Email sent successfully: {message_id}")
        print(f"SUCCESS: Email sent (Message ID: {message_id})", flush=True)
        
        return True
        
    except HttpError as e:
        error_details = e.content.decode('utf-8') if e.content else str(e)
        logger.error(f"Gmail API error: {error_details}")
        print(f"ERROR: Failed to send email: {error_details}", flush=True)
        return False
        
    except Exception as e:
        logger.error(f"Error sending email: {e}", exc_info=True)
        print(f"ERROR: Failed to send email: {e}", flush=True)
        return False

