"""
Slack Admin API for channel creation (Enterprise Grid only).

This API bypasses regular workspace restrictions and works on Enterprise Grid plans.
Requires admin.conversations:write scope on a user token.
"""
import logging
import requests
import re
from typing import Dict, Optional, List

logger = logging.getLogger(__name__)

SLACK_API_BASE = "https://slack.com/api"
REQUEST_TIMEOUT = 30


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


def create_channel_admin_api(
    company_name: str,
    user_token: str,
    team_id: str,
    is_private: bool = True,
    dry_run: bool = False
) -> Optional[Dict[str, str]]:
    """
    Create a channel using Slack Admin API (Enterprise Grid only).
    
    This method uses admin.conversations.create which bypasses regular
    workspace restrictions.
    
    Args:
        company_name: Company name for channel
        user_token: Slack user token with admin.conversations:write scope
        team_id: Workspace/Team ID (starts with T)
        is_private: Create private channel (default True)
        dry_run: If True, skip actual creation
        
    Returns:
        Dictionary with channel info if successful, None if failed
    """
    logger.info("=" * 60)
    logger.info("Creating Slack Channel (Admin API)")
    logger.info("=" * 60)
    logger.info(f"Company: {company_name}")
    logger.info(f"Team ID: {team_id}")
    logger.info(f"Private: {is_private}")
    
    print("\n" + "=" * 80, flush=True)
    print("Creating Slack Channel (Admin API - Enterprise Grid)", flush=True)
    print("=" * 80, flush=True)
    print(f"Company: {company_name}", flush=True)
    print(f"Private: {is_private}", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would create channel via Admin API for {company_name}")
        print(f"[DRY RUN] Would create channel: {company_name}-admin", flush=True)
        return {
            "id": "DRY_RUN_CHANNEL_ID",
            "name": f"{company_name}-admin",
            "url": "https://slack.com/archives/DRY_RUN_CHANNEL_ID"
        }
    
    try:
        # Sanitize channel name
        channel_name = sanitize_channel_name(f"{company_name}-admin")
        
        logger.debug(f"Creating channel: {channel_name}")
        print(f"Creating channel: {channel_name}...", flush=True)
        
        # Use Admin API endpoint
        url = f"{SLACK_API_BASE}/admin.conversations.create"
        headers = {
            "Authorization": f"Bearer {user_token}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "name": channel_name,
            "is_private": is_private,
            "team_id": team_id
        }
        
        response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        data = response.json()
        
        if not data.get("ok"):
            error = data.get("error", "Unknown error")
            logger.error(f"Slack Admin API error: {error}")
            print(f"ERROR: Failed to create channel: {error}", flush=True)
            
            if error == "feature_not_enabled":
                print("NOTE: Admin API requires Enterprise Grid plan", flush=True)
            elif error == "missing_scope":
                print("NOTE: User token needs 'admin.conversations:write' scope", flush=True)
            
            return None
        
        channel_id = data.get("channel_id")
        
        logger.info(f"Channel created successfully via Admin API: {channel_id}")
        print(f"SUCCESS: Channel created via Admin API", flush=True)
        print(f"  Channel ID: {channel_id}", flush=True)
        print(f"  Channel Name: {channel_name}", flush=True)
        
        return {
            "id": channel_id,
            "name": channel_name,
            "url": f"https://slack.com/archives/{channel_id}"
        }
        
    except Exception as e:
        logger.error(f"Failed to create Slack channel via Admin API: {e}", exc_info=True)
        print(f"ERROR: Failed to create channel via Admin API: {e}", flush=True)
        return None


def add_members_to_channel_admin_api(
    channel_id: str,
    user_ids: List[str],
    user_token: str,
    team_id: str,
    dry_run: bool = False
) -> Dict[str, bool]:
    """
    Add members to channel using Admin API.
    
    Args:
        channel_id: Slack channel ID
        user_ids: List of Slack user IDs to add
        user_token: Slack user token with admin permissions
        team_id: Workspace/Team ID
        dry_run: If True, skip actual addition
        
    Returns:
        Dictionary mapping user_id -> success (True/False)
    """
    if not user_ids:
        logger.info("No users to add to channel")
        return {}
    
    logger.info(f"Adding {len(user_ids)} members via Admin API")
    print(f"Adding {len(user_ids)} members via Admin API...", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would add {len(user_ids)} members")
        return {uid: True for uid in user_ids}
    
    results = {}
    
    for user_id in user_ids:
        if not user_id or not user_id.strip():
            results[user_id] = False
            continue
        
        user_id = user_id.strip()
        
        try:
            url = f"{SLACK_API_BASE}/admin.conversations.invite"
            headers = {
                "Authorization": f"Bearer {user_token}",
                "Content-Type": "application/json"
            }
            payload = {
                "channel_id": channel_id,
                "user_ids": [user_id],
                "team_id": team_id
            }
            
            response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get("ok"):
                results[user_id] = True
                logger.debug(f"Added user {user_id} via Admin API")
            else:
                error = data.get("error", "Unknown error")
                logger.warning(f"User {user_id}: {error}")
                results[user_id] = False
                
        except Exception as e:
            logger.warning(f"Error adding user {user_id}: {e}")
            results[user_id] = False
    
    successful = sum(1 for v in results.values() if v)
    logger.info(f"Added {successful}/{len(user_ids)} members via Admin API")
    print(f"Result: {successful}/{len(user_ids)} members added", flush=True)
    
    return results


def get_team_id(user_token: str) -> Optional[str]:
    """
    Get workspace/team ID from user token.
    
    Args:
        user_token: Slack user token
        
    Returns:
        Team ID (starts with T) or None
    """
    try:
        url = f"{SLACK_API_BASE}/auth.test"
        headers = {
            "Authorization": f"Bearer {user_token}",
            "Content-Type": "application/json"
        }
        
        response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        
        data = response.json()
        
        if data.get("ok"):
            team_id = data.get("team_id")
            logger.info(f"Team ID: {team_id}")
            return team_id
        else:
            logger.error(f"Failed to get team ID: {data.get('error')}")
            return None
            
    except Exception as e:
        logger.error(f"Error getting team ID: {e}")
        return None

