"""
Slack integration for Phase 2.

Creates Slack channel, adds members, and sends welcome messages.
"""
import json
import logging
import os
import re
import time
from typing import Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

SLACK_API_BASE = "https://slack.com/api"
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_DELAY = 2.0


def load_slack_config(config_file: str = "Phase_2/slack_config.json") -> Dict:
    """
    Load Slack user IDs from config file.
    
    Args:
        config_file: Path to JSON config file
        
    Returns:
        Dictionary with Slack user IDs
    """
    try:
        if os.path.exists(config_file):
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                return config.get("slack_user_ids", {})
        else:
            logger.warning(f"Slack config file not found: {config_file}")
            return {}
    except Exception as e:
        logger.error(f"Error loading Slack config: {e}")
        return {}


def sanitize_channel_name(name: str) -> str:
    """
    Sanitize channel name for Slack (lowercase, no spaces, max 80 chars).
    
    Args:
        name: Original channel name
        
    Returns:
        Sanitized channel name
    """
    # Convert to lowercase
    name = name.lower()
    
    # Replace spaces and special characters with hyphens
    name = re.sub(r'[^a-z0-9-]', '-', name)
    
    # Remove multiple consecutive hyphens
    name = re.sub(r'-+', '-', name)
    
    # Remove leading/trailing hyphens
    name = name.strip('-')
    
    # Slack channel names must be 1-80 characters
    if len(name) > 80:
        name = name[:80]
    
    # Ensure it's not empty
    if not name:
        name = "channel"
    
    return name


def get_existing_channels(bot_token: str) -> List[Dict]:
    """
    Get list of all existing channels.
    
    Args:
        bot_token: Slack bot token
        
    Returns:
        List of channel dictionaries
    """
    try:
        url = f"{SLACK_API_BASE}/conversations.list"
        headers = {
            "Authorization": f"Bearer {bot_token}",
            "Content-Type": "application/json"
        }
        params = {
            "types": "private_channel",
            "exclude_archived": True,
            "limit": 1000
        }
        
        response = requests.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        data = response.json()
        if data.get("ok"):
            return data.get("channels", [])
        else:
            logger.error(f"Slack API error: {data.get('error')}")
            return []
    except Exception as e:
        logger.error(f"Error fetching channels: {e}")
        return []


def find_available_channel_name(base_name: str, bot_token: str) -> str:
    """
    Find available channel name, adding suffix if needed.
    
    Args:
        base_name: Base channel name
        bot_token: Slack bot token
        
    Returns:
        Available channel name
    """
    existing_channels = get_existing_channels(bot_token)
    existing_names = {ch.get("name", "") for ch in existing_channels}
    
    # Try base name first
    if base_name not in existing_names:
        return base_name
    
    # Try with suffix
    suffix = 2
    while True:
        candidate = f"{base_name}-{suffix}"
        if candidate not in existing_names:
            return candidate
        suffix += 1
        
        # Safety limit
        if suffix > 100:
            # Fallback to timestamp
            import time
            timestamp = int(time.time())
            return f"{base_name}-{timestamp}"


def create_slack_channel(
    company_name: str,
    bot_token: str,
    dry_run: bool = False,
    user_token: str = "",
    use_admin_api: bool = False
) -> Optional[Dict[str, str]]:
    """
    Create a private Slack channel for the client.
    
    Args:
        company_name: Company name for channel
        bot_token: Slack bot token
        dry_run: If True, skip actual creation
        user_token: Slack user token (optional, uses user permissions)
        use_admin_api: Use Admin API (Enterprise Grid only)
        
    Returns:
        Dictionary with channel info if successful, None if failed
    """
    # Try Admin API first if requested and user token available
    if use_admin_api and user_token:
        logger.info("Attempting Admin API method (Enterprise Grid)")
        print("Attempting Admin API method (Enterprise Grid)...", flush=True)
        
        from Phase_2 import slack_admin_api
        
        # Get team ID
        team_id = slack_admin_api.get_team_id(user_token)
        if team_id:
            result = slack_admin_api.create_channel_admin_api(
                company_name=company_name,
                user_token=user_token,
                team_id=team_id,
                is_private=True,
                dry_run=dry_run
            )
            if result:
                return result
            else:
                logger.warning("Admin API failed, falling back to regular API")
                print("Admin API failed, trying regular API...", flush=True)
    
    # Prefer user token if available (has more permissions)
    token_to_use = user_token if user_token else bot_token
    token_type = "User" if user_token else "Bot"
    
    logger.info("=" * 60)
    logger.info("Creating Slack Channel")
    logger.info("=" * 60)
    logger.info(f"Company: {company_name}")
    logger.info(f"Using: {token_type} token")
    
    print("\n" + "=" * 80, flush=True)
    print("Creating Slack Channel", flush=True)
    print("=" * 80, flush=True)
    print(f"Company: {company_name}", flush=True)
    print(f"Using: {token_type} token", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would create channel for {company_name}")
        print(f"[DRY RUN] Would create channel: {company_name}-admin", flush=True)
        return {
            "id": "DRY_RUN_CHANNEL_ID",
            "name": f"{company_name}-admin",
            "url": "https://slack.com/archives/DRY_RUN_CHANNEL_ID"
        }
    
    try:
        # Sanitize and prepare channel name
        base_channel_name = sanitize_channel_name(f"{company_name}-admin")
        channel_name = find_available_channel_name(base_channel_name, token_to_use)
        
        if channel_name != base_channel_name:
            logger.info(f"Channel name '{base_channel_name}' exists, using '{channel_name}'")
            print(f"Note: Using channel name '{channel_name}' (base name already exists)", flush=True)
        
        logger.debug(f"Creating channel: {channel_name}")
        print(f"Creating channel: {channel_name}...", flush=True)
        
        # Try to create channel (try private first, fallback to public if restricted)
        url = f"{SLACK_API_BASE}/conversations.create"
        headers = {
            "Authorization": f"Bearer {token_to_use}",
            "Content-Type": "application/json"
        }
        
        # Try private channel first
        payload = {
            "name": channel_name,
            "is_private": True
        }
        
        response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        data = response.json()
        
        # If private channel creation fails with restricted_action, try public channel
        if not data.get("ok") and data.get("error") == "restricted_action":
            logger.warning("Private channel creation restricted, trying public channel...")
            print("Note: Private channel creation restricted, trying public channel...", flush=True)
            
            payload = {
                "name": channel_name,
                "is_private": False  # Try public channel
            }
            
            response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            data = response.json()
        
        if not data.get("ok"):
            error = data.get("error", "Unknown error")
            logger.error(f"Slack API error: {error}")
            print(f"ERROR: Failed to create channel: {error}", flush=True)
            if error == "restricted_action":
                print("NOTE: Workspace may restrict bot channel creation. Contact workspace admin.", flush=True)
            return None
        
        channel = data.get("channel", {})
        channel_id = channel.get("id")
        channel_name_actual = channel.get("name")
        
        logger.info(f"Channel created successfully: {channel_id}")
        print(f"SUCCESS: Channel created", flush=True)
        print(f"  Channel ID: {channel_id}", flush=True)
        print(f"  Channel Name: {channel_name_actual}", flush=True)
        
        return {
            "id": channel_id,
            "name": channel_name_actual,
            "url": f"https://slack.com/archives/{channel_id}"
        }
        
    except Exception as e:
        logger.error(f"Failed to create Slack channel: {e}", exc_info=True)
        print(f"ERROR: Failed to create channel: {e}", flush=True)
        return None


def add_members_to_channel(
    channel_id: str,
    user_ids: List[str],
    bot_token: str,
    dry_run: bool = False
) -> Dict[str, bool]:
    """
    Add members to Slack channel with retry logic.
    
    Args:
        channel_id: Slack channel ID
        user_ids: List of Slack user IDs to add
        bot_token: Slack bot token
        dry_run: If True, skip actual addition
        
    Returns:
        Dictionary mapping user_id -> success (True/False)
    """
    if not user_ids:
        logger.info("No users to add to channel")
        return {}
    
    logger.info(f"Adding {len(user_ids)} members to channel {channel_id}")
    print(f"Adding {len(user_ids)} members to channel...", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would add {len(user_ids)} members")
        return {uid: True for uid in user_ids}
    
    results = {}
    
    # Try adding all users
    for user_id in user_ids:
        if not user_id or not user_id.strip():
            logger.warning(f"Skipping empty user ID")
            results[user_id] = False
            continue
        
        user_id = user_id.strip()
        success = False
        
        # Retry logic
        for attempt in range(MAX_RETRIES):
            try:
                url = f"{SLACK_API_BASE}/conversations.invite"
                headers = {
                    "Authorization": f"Bearer {bot_token}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "channel": channel_id,
                    "users": user_id
                }
                
                response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
                response.raise_for_status()
                
                data = response.json()
                
                if data.get("ok"):
                    success = True
                    logger.debug(f"Added user {user_id} to channel")
                    break
                else:
                    error = data.get("error", "Unknown error")
                    # Some errors are non-retryable
                    if error in ["already_in_channel", "user_not_found", "invalid_user"]:
                        logger.warning(f"User {user_id}: {error}")
                        break
                    else:
                        logger.warning(f"User {user_id} attempt {attempt + 1}: {error}")
                        if attempt < MAX_RETRIES - 1:
                            time.sleep(RETRY_DELAY)
                
            except Exception as e:
                logger.warning(f"Error adding user {user_id} (attempt {attempt + 1}): {e}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY)
        
        results[user_id] = success
        
        if success:
            print(f"  Added: {user_id}", flush=True)
        else:
            print(f"  FAILED: {user_id}", flush=True)
    
    successful = sum(1 for v in results.values() if v)
    failed = len(results) - successful
    
    logger.info(f"Added {successful}/{len(user_ids)} members successfully")
    print(f"Result: {successful}/{len(user_ids)} members added", flush=True)
    
    return results


def get_user_id_from_email(email: str, bot_token: str) -> Optional[str]:
    """
    Get Slack user ID from email address.
    
    Args:
        email: Email address
        bot_token: Slack bot token
        
    Returns:
        Slack user ID if found, None otherwise
    """
    try:
        url = f"{SLACK_API_BASE}/users.lookupByEmail"
        headers = {
            "Authorization": f"Bearer {bot_token}",
            "Content-Type": "application/json"
        }
        params = {"email": email}
        
        response = requests.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        data = response.json()
        if data.get("ok"):
            user = data.get("user", {})
            return user.get("id")
        else:
            logger.warning(f"User not found for email {email}: {data.get('error')}")
            return None
    except Exception as e:
        logger.warning(f"Error looking up user by email {email}: {e}")
        return None


def invite_external_user_to_channel(
    channel_id: str,
    email: str,
    user_token: str,
    dry_run: bool = False
) -> bool:
    """
    Invite external user to Slack Connect channel.
    
    Args:
        channel_id: Slack channel ID
        email: External user's email address
        user_token: Slack user token (needs conversations:write scope)
        dry_run: If True, skip actual invitation
        
    Returns:
        True if invitation sent successfully, False otherwise
    """
    logger.info(f"Inviting external user to Slack Connect: {email}")
    print(f"Inviting external user: {email}...", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would invite {email} to channel {channel_id}")
        print(f"[DRY RUN] Would send Slack Connect invitation", flush=True)
        return True
    
    try:
        url = f"{SLACK_API_BASE}/conversations.inviteShared"
        headers = {
            "Authorization": f"Bearer {user_token}",
            "Content-Type": "application/json"
        }
        payload = {
            "channel": channel_id,
            "emails": email,
            "external_limited": False  # Full access to channel
        }
        
        response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        data = response.json()
        if data.get("ok"):
            logger.info(f"Slack Connect invitation sent to {email}")
            print(f"SUCCESS: Invitation sent to {email}", flush=True)
            print(f"  Client will receive email from Slack to join channel", flush=True)
            return True
        else:
            error = data.get("error", "unknown_error")
            if error == "not_an_externally_shared_channel":
                logger.warning(f"Channel {channel_id} is not configured for Slack Connect")
                print(f"NOTE: Channel needs to be converted to Slack Connect channel", flush=True)
                return False
            elif error == "already_invited":
                logger.info(f"User {email} already invited")
                print(f"NOTE: {email} already invited", flush=True)
                return True
            else:
                logger.error(f"Failed to invite external user: {error}")
                print(f"ERROR: Failed to invite: {error}", flush=True)
                return False
    except Exception as e:
        logger.error(f"Error inviting external user {email}: {e}")
        print(f"ERROR: Failed to send invitation: {e}", flush=True)
        return False


def convert_channel_to_external(
    channel_id: str,
    user_token: str,
    dry_run: bool = False
) -> bool:
    """
    Convert channel to Slack Connect (external shared channel).
    
    Args:
        channel_id: Slack channel ID
        user_token: Slack user token
        dry_run: If True, skip actual conversion
        
    Returns:
        True if successful, False otherwise
    """
    logger.info(f"Converting channel {channel_id} to Slack Connect")
    print(f"Converting channel to Slack Connect...", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would convert channel to external")
        print(f"[DRY RUN] Would convert to Slack Connect", flush=True)
        return True
    
    try:
        url = f"{SLACK_API_BASE}/conversations.convertToShared"
        headers = {
            "Authorization": f"Bearer {user_token}",
            "Content-Type": "application/json"
        }
        payload = {
            "channel": channel_id
        }
        
        response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        data = response.json()
        if data.get("ok"):
            logger.info(f"Channel converted to Slack Connect successfully")
            print(f"SUCCESS: Channel is now a Slack Connect channel", flush=True)
            return True
        else:
            error = data.get("error", "unknown_error")
            if error == "already_shared":
                logger.info(f"Channel is already a Slack Connect channel")
                print(f"NOTE: Channel already configured for Slack Connect", flush=True)
                return True
            else:
                logger.error(f"Failed to convert channel: {error}")
                print(f"ERROR: Failed to convert: {error}", flush=True)
                return False
    except Exception as e:
        logger.error(f"Error converting channel to external: {e}")
        print(f"ERROR: Failed to convert channel: {e}", flush=True)
        return False


def send_slack_message(
    channel_id: str,
    message: str,
    bot_token: str,
    dry_run: bool = False
) -> bool:
    """
    Send a message to a Slack channel.
    
    Args:
        channel_id: Slack channel ID
        message: Message text
        bot_token: Slack bot token
        dry_run: If True, skip actual sending
        
    Returns:
        True if successful, False otherwise
    """
    logger.info(f"Sending welcome message to channel {channel_id}")
    print(f"Sending welcome message...", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would send message to channel")
        print(f"[DRY RUN] Would send message", flush=True)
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
            logger.info("Welcome message sent successfully")
            print(f"SUCCESS: Welcome message sent", flush=True)
            return True
        else:
            error = data.get("error", "Unknown error")
            logger.error(f"Failed to send message: {error}")
            print(f"ERROR: Failed to send message: {error}", flush=True)
            return False
            
    except Exception as e:
        logger.error(f"Error sending Slack message: {e}", exc_info=True)
        print(f"ERROR: Failed to send message: {e}", flush=True)
        return False


def format_welcome_message(
    template: str,
    client_name: str,
    company_name: str,
    drive_folder_link: str = "",
    clickup_list_link: str = "",
    data_warehouse_link: str = "",
    appointment_tracker_link: str = ""
) -> str:
    """
    Format welcome message template with variables.
    
    Args:
        template: Message template with {variables}
        client_name: Client name
        company_name: Company name
        drive_folder_link: Drive folder URL
        clickup_list_link: ClickUp list URL
        data_warehouse_link: Data Warehouse sheet URL
        appointment_tracker_link: Appointment Tracker sheet URL
        
    Returns:
        Formatted message
    """
    message = template
    message = message.replace("{client_name}", client_name)
    message = message.replace("{company_name}", company_name)
    message = message.replace("{drive_folder_link}", drive_folder_link)
    message = message.replace("{clickup_list_link}", clickup_list_link)
    message = message.replace("{data_warehouse_link}", data_warehouse_link)
    message = message.replace("{appointment_tracker_link}", appointment_tracker_link)
    
    return message


def process_slack_integration(
    client_name: str,
    company_name: str,
    client_email: str,
    bot_token: str,
    welcome_message_template: str,
    drive_folder_link: str = "",
    clickup_list_link: str = "",
    data_warehouse_link: str = "",
    appointment_tracker_link: str = "",
    config_file: str = "Phase_2/slack_config.json",
    user_token: str = "",
    dry_run: bool = False
) -> Optional[Dict[str, any]]:
    """
    Complete Slack integration: create channel, add members, send welcome message.
    
    Args:
        client_name: Client name
        company_name: Company name
        client_email: Client email address
        bot_token: Slack bot token
        welcome_message_template: Welcome message template
        drive_folder_link: Drive folder URL
        clickup_list_link: ClickUp list URL
        data_warehouse_link: Data Warehouse sheet URL
        appointment_tracker_link: Appointment Tracker sheet URL
        config_file: Path to Slack config file
        dry_run: If True, skip actual operations
        
    Returns:
        Dictionary with results if successful, None if failed
    """
    logger.info("=" * 60)
    logger.info("SLACK INTEGRATION")
    logger.info("=" * 60)
    
    print("\n" + "=" * 80, flush=True)
    print("SLACK INTEGRATION", flush=True)
    print("=" * 80, flush=True)
    
    results = {
        "channel_created": False,
        "members_added": False,
        "message_sent": False,
        "channel_id": None,
        "channel_name": None,
        "channel_url": None,
        "member_results": {}
    }
    
    # Step 1: Create channel
    print("\nStep 1/3: Creating Slack channel...", flush=True)
    logger.info("Step 1/3: Creating Slack channel")
    
    channel_info = create_slack_channel(
        company_name=company_name,
        bot_token=bot_token,
        user_token=user_token,
        use_admin_api=True,  # Try Admin API first (Enterprise Grid)
        dry_run=dry_run
    )
    
    if not channel_info:
        logger.error("Failed to create Slack channel")
        print("ERROR: Failed to create channel", flush=True)
        return None
    
    results["channel_created"] = True
    results["channel_id"] = channel_info["id"]
    results["channel_name"] = channel_info["name"]
    results["channel_url"] = channel_info["url"]
    
    # Wait for Slack to propagate the channel (prevents channel_not_found errors)
    import time
    logger.info("Waiting 3 seconds for Slack to propagate the channel...")
    print("Waiting for Slack to propagate the channel...", flush=True)
    time.sleep(3)
    
    # Step 2: Add members
    print("\nStep 2/3: Adding members to channel...", flush=True)
    logger.info("Step 2/3: Adding members to channel")
    
    # Load user IDs from config
    config = load_slack_config(config_file)
    
    user_ids_to_add = []
    
    # Add client success team
    cs_team = config.get("client_success_team", [])
    if isinstance(cs_team, list):
        user_ids_to_add.extend(cs_team)
    elif cs_team:
        user_ids_to_add.append(cs_team)
    
    # Add Jason
    jason_id = config.get("jason", "")
    if jason_id:
        user_ids_to_add.append(jason_id)
    
    # Add Bolaji
    bolaji_id = config.get("bolaji", "")
    if bolaji_id:
        user_ids_to_add.append(bolaji_id)
    
    # Add HR Team
    hr_team = config.get("hr_team", [])
    if isinstance(hr_team, list):
        user_ids_to_add.extend(hr_team)
    elif hr_team:
        user_ids_to_add.append(hr_team)
    
    # Add CCDocs AI Helper Bot
    bot_id = config.get("ccdocs_ai_helper_bot", "")
    if bot_id:
        user_ids_to_add.append(bot_id)
    
    # Try to get client Slack user ID from email
    client_slack_id = None
    if client_email:
        logger.info(f"Looking up Slack user for client email: {client_email}")
        client_slack_id = get_user_id_from_email(client_email, bot_token)
        if client_slack_id:
            user_ids_to_add.append(client_slack_id)
            logger.info(f"Found client Slack ID: {client_slack_id}")
        else:
            logger.warning(f"Could not find Slack user for email: {client_email}")
    
    # Remove duplicates and empty values
    user_ids_to_add = list(set([uid for uid in user_ids_to_add if uid]))
    
    if user_ids_to_add:
        # Use user token if channel was created with it, otherwise use bot token
        token_to_use = user_token if user_token else bot_token
        member_results = add_members_to_channel(
            channel_id=channel_info["id"],
            user_ids=user_ids_to_add,
            bot_token=token_to_use,
            dry_run=dry_run
        )
        results["member_results"] = member_results
        
        # Check if at least some members were added
        successful_adds = sum(1 for v in member_results.values() if v)
        if successful_adds > 0:
            results["members_added"] = True
            logger.info(f"Successfully added {successful_adds} members")
        else:
            logger.warning("Failed to add any members to channel")
            print("WARNING: Failed to add members to channel", flush=True)
    else:
        logger.warning("No user IDs configured to add to channel")
        print("WARNING: No user IDs configured", flush=True)
    
    # Step 2.5: Slack Connect - Invite external client
    if client_email and user_token:
        print("\nStep 2.5/4: Inviting client via Slack Connect...", flush=True)
        logger.info("Step 2.5/4: Inviting client via Slack Connect")
        
        # First, convert channel to Slack Connect (external shared channel)
        converted = convert_channel_to_external(
            channel_id=channel_info["id"],
            user_token=user_token,
            dry_run=dry_run
        )
        
        if converted:
            # Now invite the external client email
            client_invited = invite_external_user_to_channel(
                channel_id=channel_info["id"],
                email=client_email,
                user_token=user_token,
                dry_run=dry_run
            )
            
            results["client_invited"] = client_invited
            
            if client_invited:
                print(f"SUCCESS: Slack Connect invitation sent to {client_email}", flush=True)
                logger.info(f"Client invited via Slack Connect: {client_email}")
            else:
                print(f"WARNING: Could not invite client to Slack Connect", flush=True)
                logger.warning("Failed to invite client via Slack Connect")
        else:
            print(f"WARNING: Could not convert channel to Slack Connect", flush=True)
            logger.warning("Failed to convert channel to Slack Connect")
            results["client_invited"] = False
    else:
        if not client_email:
            print("SKIPPED: No client email provided for Slack Connect", flush=True)
            logger.info("Skipping Slack Connect - no client email")
        elif not user_token:
            print("SKIPPED: User token required for Slack Connect", flush=True)
            logger.info("Skipping Slack Connect - no user token")
        results["client_invited"] = False
    
    # Step 3: Send welcome message
    print("\nStep 3/4: Sending welcome message...", flush=True)
    logger.info("Step 3/4: Sending welcome message")
    
    welcome_message = format_welcome_message(
        template=welcome_message_template,
        client_name=client_name,
        company_name=company_name,
        drive_folder_link=drive_folder_link,
        clickup_list_link=clickup_list_link,
        data_warehouse_link=data_warehouse_link,
        appointment_tracker_link=appointment_tracker_link
    )
    
    # Use same token as used for channel creation and member addition
    token_to_use = user_token if user_token else bot_token
    message_sent = send_slack_message(
        channel_id=channel_info["id"],
        message=welcome_message,
        bot_token=token_to_use,
        dry_run=dry_run
    )
    
    results["message_sent"] = message_sent
    
    # Determine overall success
    # Channel must be created, and either members added OR message sent
    if results["channel_created"] and (results["members_added"] or results["message_sent"]):
        print("\n" + "=" * 80, flush=True)
        print("SLACK INTEGRATION COMPLETED", flush=True)
        if results.get("client_invited"):
            print(f"  - Slack Connect: Client invited ({client_email})", flush=True)
            print(f"  - Client will receive email from Slack to join channel", flush=True)
        print("=" * 80, flush=True)
        logger.info("=" * 60)
        logger.info("SLACK INTEGRATION COMPLETED")
        if results.get("client_invited"):
            logger.info(f"Slack Connect invitation sent to {client_email}")
        logger.info("=" * 60)
        return results
    else:
        print("\n" + "=" * 80, flush=True)
        print("SLACK INTEGRATION PARTIALLY COMPLETED", flush=True)
        if not results["channel_created"]:
            print("  - Channel: FAILED", flush=True)
        if not results["members_added"]:
            print("  - Members: FAILED (retried, still failed)", flush=True)
        if not results["message_sent"]:
            print("  - Message: FAILED", flush=True)
        print("=" * 80, flush=True)
        logger.warning("Slack integration partially completed")
        return results

