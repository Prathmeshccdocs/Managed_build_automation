"""
ClickUp task creation for Phase 2.

Creates a task in the Client List with the client company name.
"""
import logging
from typing import Dict, Optional

from Phase_1.settings import Settings
from Phase_1 import clickup

logger = logging.getLogger(__name__)

# Client List ID from analysis
CLIENT_LIST_ID = "900300693291"

# Status ID for "storm clients" status
# From analysis: status ID is "sc900300693291_nFg7VM1B"
STORM_CLIENTS_STATUS_ID = "sc900300693291_nFg7VM1B"


def create_client_task(
    company_name: str,
    settings: Settings,
    dry_run: bool = False
) -> Optional[Dict[str, str]]:
    """
    Create a new task in the Client List with the company name.
    
    Args:
        company_name: Company name from GHL form (will be task name)
        settings: Application settings (for ClickUp API)
        dry_run: If True, skip actual creation
        
    Returns:
        Dictionary with task info if successful, None if failed
    """
    logger.info("=" * 60)
    logger.info("Creating ClickUp task in Client List")
    logger.info("=" * 60)
    logger.info(f"Company Name: {company_name}")
    logger.info(f"List ID: {CLIENT_LIST_ID}")
    logger.info(f"Status: storm clients ({STORM_CLIENTS_STATUS_ID})")
    
    print("\n" + "=" * 80, flush=True)
    print("Creating ClickUp Task in Client List", flush=True)
    print("=" * 80, flush=True)
    print(f"Company Name: {company_name}", flush=True)
    print(f"List ID: {CLIENT_LIST_ID}", flush=True)
    print(f"Status: storm clients", flush=True)
    
    if dry_run:
        logger.info(f"[DRY RUN] Would create task '{company_name}' in Client List")
        print(f"[DRY RUN] Would create task: {company_name}", flush=True)
        return {
            "id": "DRY_RUN_TASK_ID",
            "name": company_name,
            "url": f"https://app.clickup.com/t/DRY_RUN_TASK_ID"
        }
    
    try:
        # Build task payload
        # ClickUp API expects status as an object with "status" field (the status name)
        task_payload = {
            "name": company_name,
            "status": "storm clients",  # Status name, not ID
            "notify_all": False
        }
        
        logger.debug(f"Task payload: {task_payload}")
        print(f"Creating task: {company_name}...", flush=True)
        
        # Create task using existing ClickUp function
        task = clickup.create_task(
            list_id=CLIENT_LIST_ID,
            task_data=task_payload,
            settings=settings
        )
        
        task_id = task.get("id")
        task_name = task.get("name")
        task_url = task.get("url", f"https://app.clickup.com/t/{task_id}")
        
        logger.info(f"Task created successfully: {task_id}")
        logger.info(f"Task URL: {task_url}")
        print(f"SUCCESS: Task created", flush=True)
        print(f"  Task ID: {task_id}", flush=True)
        print(f"  Task Name: {task_name}", flush=True)
        print(f"  Task URL: {task_url}", flush=True)
        
        return {
            "id": task_id,
            "name": task_name,
            "url": task_url
        }
        
    except Exception as e:
        logger.error(f"Failed to create ClickUp task: {e}", exc_info=True)
        print(f"ERROR: Failed to create task: {e}", flush=True)
        return None

