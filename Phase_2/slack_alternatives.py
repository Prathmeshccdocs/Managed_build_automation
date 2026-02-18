"""
Alternative Slack integration methods that don't require channel creation.

These methods work around workspace restrictions on channel creation.
"""
import logging
import requests
from typing import Dict, Optional, List

logger = logging.getLogger(__name__)

SLACK_API_BASE = "https://slack.com/api"
REQUEST_TIMEOUT = 30


def send_message_to_existing_channel(
    channel_id: str,
    message: str,
    bot_token: str,
    dry_run: bool = False
) -> bool:
    """
    Send a message to an existing Slack channel.
    
    Args:
        channel_id: Existing channel ID (e.g., "C1234567890")
        message: Message text to send
        bot_token: Slack bot token
        dry_run: If True, skip actual sending
        
    Returns:
        True if successful, False otherwise
    """
    logger.info(f"Sending message to existing channel: {channel_id}")
    
    if dry_run:
        logger.info(f"[DRY RUN] Would send message to channel {channel_id}")
        return True
    
    try:
        url = f"{SLACK_API_BASE}/chat.postMessage"
        headers = {
            "Authorization": f"Bearer {bot_token}",
            "Content-Type": "application/json"
        }
        payload = {
            "channel": channel_id,
            "text": message
        }
        
        response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("ok"):
            logger.info("Message sent successfully")
            return True
        else:
            logger.error(f"Failed to send message: {data.get('error')}")
            return False
            
    except Exception as e:
        logger.error(f"Error sending message: {e}", exc_info=True)
        return False


def send_dm_to_user(
    user_id: str,
    message: str,
    bot_token: str,
    dry_run: bool = False
) -> bool:
    """
    Send a direct message to a Slack user.
    
    Args:
        user_id: Slack user ID (e.g., "U1234567890")
        message: Message text
        bot_token: Slack bot token
        dry_run: If True, skip actual sending
        
    Returns:
        True if successful, False otherwise
    """
    logger.info(f"Sending DM to user: {user_id}")
    
    if dry_run:
        logger.info(f"[DRY RUN] Would send DM to user {user_id}")
        return True
    
    try:
        # Open DM conversation
        url = f"{SLACK_API_BASE}/conversations.open"
        headers = {
            "Authorization": f"Bearer {bot_token}",
            "Content-Type": "application/json"
        }
        payload = {"users": user_id}
        
        response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        data = response.json()
        
        if not data.get("ok"):
            logger.error(f"Failed to open DM: {data.get('error')}")
            return False
        
        channel_id = data.get("channel", {}).get("id")
        
        # Send message
        return send_message_to_existing_channel(channel_id, message, bot_token, dry_run)
        
    except Exception as e:
        logger.error(f"Error sending DM: {e}", exc_info=True)
        return False


def use_slack_webhook(
    webhook_url: str,
    message: str,
    dry_run: bool = False
) -> bool:
    """
    Send message using Slack Incoming Webhook (no token needed).
    
    Args:
        webhook_url: Slack webhook URL
        message: Message text
        dry_run: If True, skip actual sending
        
    Returns:
        True if successful, False otherwise
    """
    logger.info("Sending message via Slack webhook")
    
    if dry_run:
        logger.info(f"[DRY RUN] Would send webhook message")
        return True
    
    try:
        payload = {"text": message}
        
        response = requests.post(webhook_url, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        if response.status_code == 200:
            logger.info("Webhook message sent successfully")
            return True
        else:
            logger.error(f"Webhook failed: {response.status_code}")
            return False
            
    except Exception as e:
        logger.error(f"Error sending webhook: {e}", exc_info=True)
        return False


def process_slack_alternative(
    client_name: str,
    company_name: str,
    client_email: str,
    bot_token: str,
    welcome_message_template: str,
    drive_folder_link: str = "",
    clickup_list_link: str = "",
    data_warehouse_link: str = "",
    appointment_tracker_link: str = "",
    method: str = "default_channel",  # "default_channel", "dm", or "webhook"
    default_channel_id: str = "",
    webhook_url: str = "",
    dry_run: bool = False
) -> Optional[Dict]:
    """
    Alternative Slack integration that doesn't require channel creation.
    
    Methods:
    1. "default_channel" - Send to a pre-configured default channel
    2. "dm" - Send direct message to client
    3. "webhook" - Use Slack webhook (no token needed)
    
    Args:
        client_name: Client name
        company_name: Company name
        client_email: Client email
        bot_token: Slack bot token
        welcome_message_template: Welcome message template
        drive_folder_link: Drive folder URL
        clickup_list_link: ClickUp list URL
        data_warehouse_link: Data Warehouse sheet URL
        appointment_tracker_link: Appointment Tracker sheet URL
        method: Integration method ("default_channel", "dm", or "webhook")
        default_channel_id: Default channel ID (for method="default_channel")
        webhook_url: Webhook URL (for method="webhook")
        dry_run: If True, skip actual operations
        
    Returns:
        Dictionary with results
    """
    from Phase_2.slack import format_welcome_message, get_user_id_from_email
    
    logger.info("=" * 60)
    logger.info("SLACK INTEGRATION (ALTERNATIVE METHOD)")
    logger.info("=" * 60)
    logger.info(f"Method: {method}")
    
    print("\n" + "=" * 80, flush=True)
    print("SLACK INTEGRATION (ALTERNATIVE METHOD)", flush=True)
    print("=" * 80, flush=True)
    print(f"Method: {method}", flush=True)
    
    results = {
        "method": method,
        "message_sent": False
    }
    
    # Format welcome message
    welcome_message = format_welcome_message(
        template=welcome_message_template,
        client_name=client_name,
        company_name=company_name,
        drive_folder_link=drive_folder_link,
        clickup_list_link=clickup_list_link,
        data_warehouse_link=data_warehouse_link,
        appointment_tracker_link=appointment_tracker_link
    )
    
    # Add header to message
    header = f"🎉 New Client Onboarded: {company_name}\n\n"
    full_message = header + welcome_message
    
    success = False
    
    if method == "default_channel":
        if not default_channel_id:
            logger.error("Default channel ID not provided")
            print("ERROR: Default channel ID required for this method", flush=True)
            return None
        
        print(f"Sending message to default channel: {default_channel_id}", flush=True)
        success = send_message_to_existing_channel(
            channel_id=default_channel_id,
            message=full_message,
            bot_token=bot_token,
            dry_run=dry_run
        )
        
    elif method == "dm":
        # Get client Slack user ID from email
        print(f"Looking up client Slack user by email: {client_email}", flush=True)
        client_slack_id = get_user_id_from_email(client_email, bot_token)
        
        if not client_slack_id:
            logger.warning(f"Client not found in Slack: {client_email}")
            print(f"WARNING: Client not found in Slack, cannot send DM", flush=True)
            return None
        
        print(f"Sending DM to client: {client_slack_id}", flush=True)
        success = send_dm_to_user(
            user_id=client_slack_id,
            message=full_message,
            bot_token=bot_token,
            dry_run=dry_run
        )
        
    elif method == "webhook":
        if not webhook_url:
            logger.error("Webhook URL not provided")
            print("ERROR: Webhook URL required for this method", flush=True)
            return None
        
        print(f"Sending message via webhook", flush=True)
        success = use_slack_webhook(
            webhook_url=webhook_url,
            message=full_message,
            dry_run=dry_run
        )
    
    else:
        logger.error(f"Unknown method: {method}")
        print(f"ERROR: Unknown method: {method}", flush=True)
        return None
    
    results["message_sent"] = success
    
    if success:
        print("SUCCESS: Welcome message sent!", flush=True)
        logger.info("Alternative Slack integration completed successfully")
    else:
        print("ERROR: Failed to send message", flush=True)
        logger.error("Alternative Slack integration failed")
    
    return results

