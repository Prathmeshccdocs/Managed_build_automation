"""
Email sending using Gmail API with OAuth token credentials.

Uses token.json file for OAuth authentication instead of service account.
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


def send_onboarding_email(
    token_file: str,
    sender_email: str,
    recipient_email: str,
    client_name: str,
    company_name: str,
    dry_run: bool = False,
    settings: any = None
) -> bool:
    """
    Send onboarding email with form link and calendar sync instructions.
    
    Args:
        token_file: Path to token.json file
        sender_email: Email address to send from
        recipient_email: Recipient email address
        client_name: Client's name
        company_name: Company name
        dry_run: If True, skip actual sending
        settings: Application settings object
        
    Returns:
        True if successful, False otherwise
    """
    logger.info("=" * 60)
    logger.info("Sending Onboarding Email")
    logger.info("=" * 60)
    logger.info(f"To: {recipient_email}")
    logger.info(f"From: {sender_email}")
    logger.info(f"Client: {client_name}")
    logger.info(f"Company: {company_name}")
    
    print("\n" + "=" * 80, flush=True)
    print("Sending Onboarding Email", flush=True)
    print("=" * 80, flush=True)
    print(f"To: {recipient_email}", flush=True)
    print(f"From: {sender_email}", flush=True)
    print(f"Client: {client_name}", flush=True)
    print(f"Company: {company_name}", flush=True)
    
    # Email content
    subject = "Complete Your Onboarding"
    
    # Use settings if provided, fallback to generic placeholders (we removed hardcoded specific IDs)
    onboarding_form_url = settings.onboarding_form_url if settings and settings.onboarding_form_url else "https://api.leadconnectorhq.com/widget/form/YOUR_FORM_ID"
    loom_video_url = settings.loom_video_url if settings and settings.loom_video_url else "https://www.loom.com/share/YOUR_VIDEO_ID"
    
    # Plain text body
    body_text = f"""Hello {client_name},

Welcome to CCDocs! We're excited to have {company_name} on board.

To complete your onboarding, please follow these steps:

1. Complete the Onboarding Form:
   {onboarding_form_url}

2. Watch the Setup Video:
   {loom_video_url}
   This video will guide you through syncing your calendar with ours.

3. Sync Your Calendar:
   Please sync your calendar with ours as shown in the video above. This is essential for scheduling appointments and managing your availability.

If you have any questions or need assistance, please don't hesitate to reach out.

Best regards,
CCDocs Team
"""
    
    # HTML body
    body_html = f"""<html>
<head></head>
<body>
    <p>Hello {client_name},</p>
    
    <p>Welcome to CCDocs! We're excited to have <strong>{company_name}</strong> on board.</p>
    
    <p>To complete your onboarding, please follow these steps:</p>
    
    <ol>
        <li><strong>Complete the Onboarding Form:</strong><br>
            <a href="{onboarding_form_url}">{onboarding_form_url}</a>
        </li>
        <li><strong>Watch the Setup Video:</strong><br>
            <a href="{loom_video_url}">{loom_video_url}</a><br>
            This video will guide you through syncing your calendar with ours.
        </li>
        <li><strong>Sync Your Calendar:</strong><br>
            Please sync your calendar with ours as shown in the video above. This is essential for scheduling appointments and managing your availability.
        </li>
    </ol>
    
    <p>If you have any questions or need assistance, please don't hesitate to reach out.</p>
    
    <p>Best regards,<br>
    CCDocs Team</p>
</body>
</html>"""
    
    if dry_run:
        logger.info(f"[DRY RUN] Would send onboarding email to {recipient_email}")
        print(f"[DRY RUN] Would send onboarding email", flush=True)
        print(f"Subject: {subject}", flush=True)
        print(f"Body preview: {body_text[:200]}...", flush=True)
        return True
    
    try:
        # Get Gmail service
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
        logger.info(f"Onboarding email sent successfully: {message_id}")
        print(f"SUCCESS: Onboarding email sent (Message ID: {message_id})", flush=True)
        
        return True
        
    except HttpError as e:
        error_details = e.content.decode('utf-8') if e.content else str(e)
        logger.error(f"Gmail API error: {error_details}")
        print(f"ERROR: Failed to send onboarding email: {error_details}", flush=True)
        return False
        
    except Exception as e:
        logger.error(f"Error sending onboarding email: {e}", exc_info=True)
        print(f"ERROR: Failed to send onboarding email: {e}", flush=True)
        return False


