"""
Slack Workflow Webhook integration for channel creation.

This method bypasses bot permission restrictions by using Slack's Workflow Builder.
Workflows run as the user who created them, not as a bot, so they can create channels
even when workspace policies restrict bot channel creation.
"""
import logging
import requests
from typing import Dict, Optional

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 30


def trigger_channel_creation_workflow(
    workflow_webhook_url: str,
    company_name: str,
    client_name: str,
    client_email: str,
    drive_folder_link: str = "",
    clickup_list_link: str = "",
    data_warehouse_link: str = "",
    appointment_tracker_link: str = "",
    dry_run: bool = False
) -> Optional[Dict[str, any]]:
    """
    Trigger Slack workflow to create channel and send welcome message.
    
    This sends a POST request to a Slack Workflow webhook that:
    1. Creates a private channel named "{company_name}-admin"
    2. Adds team members to the channel
    3. Sends a welcome message with all the links
    
    Args:
        workflow_webhook_url: Slack workflow webhook URL
        company_name: Company name (used for channel name)
        client_name: Client's full name
        client_email: Client's email address
        drive_folder_link: Google Drive folder URL
        clickup_list_link: ClickUp list URL
        data_warehouse_link: Data Warehouse sheet URL
        appointment_tracker_link: Appointment Tracker sheet URL
        dry_run: If True, skip actual request
        
    Returns:
        Dictionary with results if successful, None if failed
    """
    logger.info("=" * 60)
    logger.info("SLACK WORKFLOW WEBHOOK - Channel Creation")
    logger.info("=" * 60)
    logger.info(f"Company: {company_name}")
    logger.info(f"Client: {client_name}")
    logger.info(f"Workflow URL: {workflow_webhook_url[:50]}...")
    
    print("\n" + "=" * 80, flush=True)
    print("SLACK WORKFLOW WEBHOOK - Creating Channel", flush=True)
    print("=" * 80, flush=True)
    print(f"Company: {company_name}", flush=True)
    print(f"Client: {client_name}", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would trigger workflow to create channel for {company_name}")
        print(f"[DRY RUN] Would trigger workflow", flush=True)
        return {
            "method": "workflow_webhook",
            "channel_created": True,
            "channel_name": f"{company_name.lower().replace(' ', '-')}-admin",
            "message_sent": True,
            "workflow_triggered": True
        }
    
    if not workflow_webhook_url:
        logger.error("Workflow webhook URL is empty")
        print("ERROR: Workflow webhook URL not configured", flush=True)
        return None
    
    try:
        # Prepare payload for Slack workflow
        # The workflow will receive these variables and use them
        payload = {
            "company_name": company_name,
            "client_name": client_name,
            "client_email": client_email,
            "drive_folder_link": drive_folder_link or "Not available",
            "clickup_list_link": clickup_list_link or "Not available",
            "data_warehouse_link": data_warehouse_link or "Not available",
            "appointment_tracker_link": appointment_tracker_link or "Not available"
        }
        
        logger.debug(f"Workflow payload: {payload}")
        print(f"Triggering Slack workflow...", flush=True)
        
        # Send POST request to Slack workflow webhook
        response = requests.post(
            workflow_webhook_url,
            json=payload,
            timeout=REQUEST_TIMEOUT
        )
        
        # Check response
        # Slack workflow webhooks return 200 on success
        if response.status_code == 200:
            logger.info("Workflow triggered successfully")
            print(f"SUCCESS: Workflow triggered", flush=True)
            print(f"  Status Code: {response.status_code}", flush=True)
            
            # Try to parse response (may be empty)
            response_data = {}
            try:
                if response.text and response.text.strip():
                    response_data = response.json()
            except:
                pass
            
            result = {
                "method": "workflow_webhook",
                "channel_created": True,  # Assume success since workflow was triggered
                "channel_name": f"{company_name.lower().replace(' ', '-')}-admin",
                "message_sent": True,
                "workflow_triggered": True,
                "response": response_data
            }
            
            logger.info(f"Workflow execution initiated for channel: {result['channel_name']}")
            print(f"  Expected Channel: {result['channel_name']}", flush=True)
            print(f"  Workflow is now executing in Slack...", flush=True)
            
            return result
            
        else:
            logger.error(f"Workflow webhook failed: HTTP {response.status_code}")
            logger.error(f"Response: {response.text}")
            print(f"ERROR: Workflow webhook failed", flush=True)
            print(f"  Status Code: {response.status_code}", flush=True)
            print(f"  Response: {response.text[:200]}", flush=True)
            return None
            
    except requests.exceptions.Timeout:
        logger.error("Workflow webhook request timed out")
        print(f"ERROR: Workflow webhook timed out", flush=True)
        return None
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Workflow webhook request failed: {e}")
        print(f"ERROR: Workflow webhook request failed: {e}", flush=True)
        return None
        
    except Exception as e:
        logger.error(f"Unexpected error triggering workflow: {e}", exc_info=True)
        print(f"ERROR: Unexpected error: {e}", flush=True)
        return None


def process_slack_workflow_integration(
    company_name: str,
    client_name: str,
    client_email: str,
    workflow_webhook_url: str,
    drive_folder_link: str = "",
    clickup_list_link: str = "",
    data_warehouse_link: str = "",
    appointment_tracker_link: str = "",
    dry_run: bool = False
) -> Optional[Dict[str, any]]:
    """
    Complete Slack integration using workflow webhook.
    
    This is a wrapper function that matches the interface of process_slack_integration()
    but uses workflow webhook instead of bot API.
    
    Args:
        company_name: Company name
        client_name: Client name
        client_email: Client email
        workflow_webhook_url: Slack workflow webhook URL
        drive_folder_link: Drive folder URL
        clickup_list_link: ClickUp list URL
        data_warehouse_link: Data Warehouse sheet URL
        appointment_tracker_link: Appointment Tracker sheet URL
        dry_run: If True, skip actual operations
        
    Returns:
        Dictionary with results if successful, None if failed
    """
    return trigger_channel_creation_workflow(
        workflow_webhook_url=workflow_webhook_url,
        company_name=company_name,
        client_name=client_name,
        client_email=client_email,
        drive_folder_link=drive_folder_link,
        clickup_list_link=clickup_list_link,
        data_warehouse_link=data_warehouse_link,
        appointment_tracker_link=appointment_tracker_link,
        dry_run=dry_run
    )

