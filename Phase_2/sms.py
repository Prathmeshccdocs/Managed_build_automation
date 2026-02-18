"""
SMS sending functionality (optional).

Currently a placeholder - implement with Twilio, AWS SNS, or other service.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def send_sms(
    phone_number: str,
    message: str,
    dry_run: bool = False
) -> bool:
    """
    Send SMS message (placeholder - not implemented yet).
    
    Args:
        phone_number: Recipient phone number
        message: Message text
        dry_run: If True, skip actual sending
        
    Returns:
        True if successful, False otherwise
    """
    logger.info("=" * 60)
    logger.info("Sending Welcome SMS")
    logger.info("=" * 60)
    logger.info(f"To: {phone_number}")
    logger.info(f"Message: {message[:50]}...")
    
    print("\n" + "=" * 80, flush=True)
    print("Sending Welcome SMS", flush=True)
    print("=" * 80, flush=True)
    print(f"To: {phone_number}", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would send SMS to {phone_number}")
        print(f"[DRY RUN] Would send SMS", flush=True)
        return True
    
    # TODO: Implement SMS sending
    # Options:
    # 1. Twilio: https://www.twilio.com/docs/sms
    # 2. AWS SNS: https://docs.aws.amazon.com/sns/latest/dg/sms_publish-to-phone.html
    # 3. Other SMS service
    
    logger.warning("SMS sending not implemented yet")
    print("WARNING: SMS sending not implemented yet", flush=True)
    print("Skipping SMS...", flush=True)
    
    return False

