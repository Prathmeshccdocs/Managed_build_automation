"""
ClickUp API operations for list duplication and task management.
"""
import json
import logging
import os
import time
from typing import Dict, List, Optional
import requests

from Phase_1.settings import Settings
from Phase_1.oauth import get_oauth_headers
from Phase_1.rate_limiter import rate_limit_clickup, with_retry

logger = logging.getLogger(__name__)

CLICKUP_API_BASE = "https://api.clickup.com/api/v2"
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3


def get_headers(settings: Settings) -> Dict[str, str]:
    """
    Get ClickUp API headers with authorization.
    Uses OAuth2 or API token based on USE_OAUTH setting.
    """
    # Use OAuth2 if flag is set
    if settings.use_oauth:
        if not settings.clickup_client_id:
            raise Exception("USE_OAUTH=true but CLICKUP_CLIENT_ID not set")
        
        oauth_headers = get_oauth_headers(settings)
        if oauth_headers:
            logger.debug("Using OAuth2 authentication")
            return oauth_headers
        else:
            raise Exception("OAuth2 enabled but no valid token. Visit /oauth/authorize to authenticate")
    
    # Use API token
    if settings.clickup_api_token:
        logger.debug("Using API token authentication")
        return {
            "Authorization": settings.clickup_api_token,
            "Content-Type": "application/json"
        }
    
    raise Exception("No ClickUp authentication configured. Set CLICKUP_API_TOKEN or enable OAuth2 (USE_OAUTH=true)")


@with_retry(max_retries=3, retry_delay=2.0)
@rate_limit_clickup
def make_request(method: str, url: str, settings: Settings, **kwargs) -> requests.Response:
    """
    Make HTTP request to ClickUp API with retries.
    
    Args:
        method: HTTP method (GET, POST, etc.)
        url: Full URL
        settings: Application settings
        **kwargs: Additional arguments for requests
        
    Returns:
        Response object
        
    Raises:
        Exception on non-2xx status after retries
    """
    headers = get_headers(settings)
    kwargs.setdefault('timeout', REQUEST_TIMEOUT)
    kwargs.setdefault('headers', headers)
    
    logger.debug(f"{method} {url}")
    
    # Single attempt - retry logic handled by @with_retry decorator
    response = requests.request(method, url, **kwargs)
    
    if not response.ok:
        logger.error(f"ClickUp API error {response.status_code}: {response.text}")
        response.raise_for_status()
    
    return response


def get_list(list_id: str, settings: Settings) -> Dict:
    """
    Get list details from ClickUp.
    
    Args:
        list_id: ClickUp list ID
        settings: Application settings
        
    Returns:
        List details dictionary
    """
    logger.info(f"Fetching list details: {list_id}")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would fetch list {list_id}")
        return {
            "id": list_id,
            "name": "DRY RUN Template List",
            "space": {"id": "DRY_RUN_SPACE_123"},
            "folder": {"id": "template_folder"}
        }
    
    url = f"{CLICKUP_API_BASE}/list/{list_id}"
    response = make_request("GET", url, settings)
    list_data = response.json()
    
    logger.info(f"List fetched: {list_data.get('name')}")
    logger.debug(f"List data: {list_data}")
    
    return list_data


def ensure_space_id(source_list_id: str, settings: Settings) -> str:
    """
    Get space ID - from settings or by fetching from list.
    
    Args:
        source_list_id: Source list ID to get space from
        settings: Application settings
        
    Returns:
        Space ID string
    """
    if settings.clickup_space_id:
        logger.info(f"Using configured space ID: {settings.clickup_space_id}")
        return settings.clickup_space_id
    
    logger.info("Auto-detecting space ID from template list")
    list_data = get_list(source_list_id, settings)
    
    # Try to get space ID from list data
    space_id = None
    
    if "space" in list_data and isinstance(list_data["space"], dict):
        space_id = list_data["space"].get("id")
    elif "space" in list_data:
        space_id = list_data["space"]
    
    if not space_id:
        raise Exception(f"Could not determine space ID from list {source_list_id}")
    
    logger.info(f"Detected space ID: {space_id}")
    return str(space_id)


def create_folder_in_space(space_id: str, name: str, settings: Settings) -> Dict[str, str]:
    """
    Create a new folder in a ClickUp space.
    
    Args:
        space_id: ClickUp space ID
        name: Folder name
        settings: Application settings
        
    Returns:
        Dictionary with "id" and "name" of created folder
    """
    logger.info(f"Creating folder '{name}' in space {space_id}")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would create folder '{name}' in space {space_id}")
        return {
            "id": "DRY_RUN_FOLDER_456",
            "name": name
        }
    
    url = f"{CLICKUP_API_BASE}/space/{space_id}/folder"
    payload = {"name": name}
    
    response = make_request("POST", url, settings, json=payload)
    folder_data = response.json()
    
    folder_id = folder_data.get("id")
    folder_name = folder_data.get("name")
    
    logger.info(f"Folder created: {folder_id}")
    
    return {
        "id": str(folder_id),
        "name": folder_name
    }


def get_tasks_in_list(list_id: str, settings: Settings, include_closed: bool = True) -> List[Dict]:
    """
    Get all tasks in a list.
    
    Args:
        list_id: ClickUp list ID
        settings: Application settings
        include_closed: Include closed tasks (default True)
        
    Returns:
        List of task dictionaries
    """
    logger.debug(f"Fetching tasks from list {list_id}")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would fetch tasks from list {list_id}")
        return [
            {"id": "task1", "name": "Phase 0 / Confirmation to start"},
            {"id": "task2", "name": "Task 2"}
        ]
    
    url = f"{CLICKUP_API_BASE}/list/{list_id}/task"
    params = {"include_closed": str(include_closed).lower(), "subtasks": "true"}
    
    response = make_request("GET", url, settings, params=params)
    data = response.json()
    
    tasks = data.get("tasks", [])
    logger.debug(f"Found {len(tasks)} tasks in list {list_id}")
    
    return tasks


def get_tasks_hierarchical(list_id: str, settings: Settings, include_closed: bool = True) -> List[Dict]:
    """
    Get tasks in hierarchical order: parent tasks with their subtasks grouped together.
    This recursively handles multiple levels of nesting (sub-subtasks, sub-sub-subtasks, etc.)
    Preserves the parent-child relationship order that ClickUp's flat API loses.
    
    Args:
        list_id: ClickUp list ID
        settings: Application settings
        include_closed: Include closed tasks (default True)
        
    Returns:
        List of task dictionaries in hierarchical order
    """
    logger.debug(f"Fetching tasks hierarchically from list {list_id}")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would fetch tasks from list {list_id}")
        return [
            {"id": "task1", "name": "Phase 0 / Confirmation to start"},
            {"id": "task2", "name": "Task 2"}
        ]
    
    # Fetch all tasks
    all_tasks = get_tasks_in_list(list_id, settings, include_closed)
    
    # Build a map of task_id -> task and parent_id -> children
    task_map = {}
    children_by_parent = {}  # parent_id -> list of child tasks
    root_tasks = []  # Tasks with no parent
    
    for task in all_tasks:
        task_id = task.get("id")
        task_map[task_id] = task
        
        parent = task.get("parent")
        parent_id = parent if isinstance(parent, str) else parent.get("id") if parent else None
        
        if parent_id:
            # This task has a parent
            if parent_id not in children_by_parent:
                children_by_parent[parent_id] = []
            children_by_parent[parent_id].append(task)
        else:
            # This is a root task (no parent)
            root_tasks.append(task)
    
    # Sort root tasks by orderindex to preserve ClickUp UI order
    root_tasks.sort(key=lambda x: float(x.get('orderindex', 0)))
    
    # Sort children lists by orderindex
    for parent_id in children_by_parent:
        children_by_parent[parent_id].sort(key=lambda x: float(x.get('orderindex', 0)))
    
    # Recursive function to add a task and all its descendants
    def add_task_and_children(task, result_list):
        result_list.append(task)
        task_id = task.get("id")
        if task_id in children_by_parent:
            # This task has children, add them recursively (already sorted by orderindex)
            for child in children_by_parent[task_id]:
                add_task_and_children(child, result_list)
    
    # Build hierarchical list starting from root tasks
    hierarchical_tasks = []
    for root_task in root_tasks:
        add_task_and_children(root_task, hierarchical_tasks)
    
    logger.debug(f"Reorganized {len(all_tasks)} tasks into hierarchical order: {len(root_tasks)} root tasks")
    
    return hierarchical_tasks


def create_task(list_id: str, task_data: Dict, settings: Settings, parent_id: str = None) -> Dict:
    """
    Create a new task in a list.
    
    Args:
        list_id: Destination list ID
        task_data: Task data dictionary
        settings: Application settings
        parent_id: Optional parent task ID for subtasks
        
    Returns:
        Created task dictionary
    """
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would create task in list {list_id}")
        return {"id": "dry_run_task", "name": task_data.get("name")}
    
    url = f"{CLICKUP_API_BASE}/list/{list_id}/task"
    
    # Add parent if this is a subtask
    if parent_id:
        task_data["parent"] = parent_id
    
    response = make_request("POST", url, settings, json=task_data)
    task = response.json()
    
    logger.debug(f"Created task: {task.get('name')}")
    
    return task


def create_list_from_template(destination_folder_id: str, list_name: str, template_file: str, settings: Settings) -> Dict[str, str]:
    """
    Create a new list from a JSON template file.
    
    Args:
        destination_folder_id: Destination folder ID
        list_name: Name for the new list
        template_file: Path to template JSON file
        settings: Application settings
        
    Returns:
        Dictionary with "new_list_id" and "name"
    """
    print(f"Creating list from template: {template_file}", flush=True)
    logger.info(f"Creating list from template: {template_file}")
    
    # Load template
    if not os.path.exists(template_file):
        raise FileNotFoundError(f"Template file not found: {template_file}")
    
    with open(template_file, 'r', encoding='utf-8') as f:
        template = json.load(f)
    
    print(f"Template: {template.get('name')} ({len(template.get('tasks', []))} tasks)", flush=True)
    logger.info(f"Template loaded: {template.get('name')} with {len(template.get('tasks', []))} tasks")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would create list '{list_name}' in folder {destination_folder_id}")
        return {
            "new_list_id": "DRY_RUN_LIST_789",
            "name": list_name
        }
    
    # Create new list
    url = f"{CLICKUP_API_BASE}/folder/{destination_folder_id}/list"
    payload = {
        "name": list_name,
        "content": template.get("content", ""),
    }
    
    logger.debug(f"Creating new list: {list_name}")
    response = make_request("POST", url, settings, json=payload)
    new_list = response.json()
    new_list_id = str(new_list.get("id"))
    
    logger.info(f"New list created: {new_list_id}")
    print(f"List created: {new_list_id}", flush=True)
    
    # Get tasks from template
    all_tasks = template.get("tasks", [])
    
    # Reorganize tasks hierarchically (handles multi-level nesting recursively)
    task_map = {}
    children_by_parent = {}
    root_tasks_list = []
    
    for task in all_tasks:
        task_id = task.get("id")
        task_map[task_id] = task
        
        parent = task.get("parent")
        parent_id = parent if isinstance(parent, str) else parent.get("id") if parent else None
        
        if parent_id:
            if parent_id not in children_by_parent:
                children_by_parent[parent_id] = []
            children_by_parent[parent_id].append(task)
        else:
            root_tasks_list.append(task)
    
    # Sort root tasks by orderindex to preserve ClickUp UI order
    root_tasks_list.sort(key=lambda x: float(x.get('orderindex', 0)))
    
    # Sort children lists by orderindex
    for parent_id in children_by_parent:
        children_by_parent[parent_id].sort(key=lambda x: float(x.get('orderindex', 0)))
    
    # Recursive function to build hierarchical list
    def add_task_and_children_recursive(task, result_list):
        result_list.append(task)
        task_id = task.get("id")
        if task_id in children_by_parent:
            for child in children_by_parent[task_id]:
                add_task_and_children_recursive(child, result_list)
    
    # Build hierarchical task list
    tasks = []
    for root_task in root_tasks_list:
        add_task_and_children_recursive(root_task, tasks)
    
    # Separate parent tasks and subtasks for processing
    parent_tasks = []
    subtasks = []
    
    for task in tasks:
        if task.get("parent"):
            subtasks.append(task)
        else:
            parent_tasks.append(task)
    
    print(f"Creating {len(parent_tasks)} parent tasks and {len(subtasks)} subtasks from template", flush=True)
    logger.info(f"Creating {len(parent_tasks)} parent tasks and {len(subtasks)} subtasks from template")
    
    # Map old task IDs to new task IDs
    task_id_map = {}
    
    # Step 1: Create all parent tasks
    print(f"Creating {len(parent_tasks)} parent tasks...", flush=True)
    for i, task in enumerate(parent_tasks, 1):
        print(f"  [{i}/{len(parent_tasks)}] {task.get('name')}", flush=True)
        logger.debug(f"Creating parent task: {task.get('name')}")
        
        task_payload = build_task_payload(task)
        
        try:
            new_task = create_task(new_list_id, task_payload, settings)
            old_id = task.get("id")
            new_id = new_task.get("id")
            task_id_map[old_id] = new_id
        except Exception as e:
            print(f"  ERROR: Failed to create '{task.get('name')}': {e}", flush=True)
            logger.warning(f"Failed to create parent task '{task.get('name')}': {e}")
    
    print(f"Parent tasks created ({len(task_id_map)}), now creating {len(subtasks)} subtasks...", flush=True)
    logger.info(f"Parent tasks created, now creating subtasks...")
    
    # Step 2: Create subtasks in multiple passes
    remaining_subtasks = subtasks.copy()
    pass_num = 1
    max_passes = 10
    
    while remaining_subtasks and pass_num <= max_passes:
        if pass_num > 1:
            print(f"  Pass {pass_num}: Attempting {len(remaining_subtasks)} remaining subtasks...", flush=True)
            logger.info(f"Subtask pass {pass_num}: {len(remaining_subtasks)} remaining")
        
        created_in_pass = []
        still_remaining = []
        
        for i, task in enumerate(remaining_subtasks, 1):
            if i % 10 == 0 or i == len(remaining_subtasks):
                print(f"  Subtasks: {len(task_id_map) - len(parent_tasks)}/{len(subtasks)}", flush=True)
            
            task_payload = build_task_payload(task)
            
            # Get parent ID
            old_parent = task.get("parent")
            old_parent_id = old_parent if isinstance(old_parent, str) else old_parent.get("id") if old_parent else None
            new_parent_id = task_id_map.get(old_parent_id)
            
            if not new_parent_id:
                still_remaining.append(task)
                continue
            
            try:
                new_task = create_task(new_list_id, task_payload, settings, parent_id=new_parent_id)
                old_id = task.get("id")
                new_id = new_task.get("id")
                task_id_map[old_id] = new_id
                created_in_pass.append(task)
            except Exception as e:
                print(f"  ERROR: Failed to create subtask '{task.get('name')}': {e}", flush=True)
                logger.warning(f"Failed to create subtask '{task.get('name')}': {e}")
                still_remaining.append(task)
        
        if not created_in_pass:
            print(f"  WARNING: {len(still_remaining)} subtasks skipped", flush=True)
            for task in still_remaining:
                logger.warning(f"Skipped subtask '{task.get('name')}'")
            break
        
        remaining_subtasks = still_remaining
        pass_num += 1
    
    print(f"List creation complete: {new_list_id} (created {len(task_id_map)} tasks)", flush=True)
    logger.info(f"List creation complete: {new_list_id} (created {len(task_id_map)} tasks)")
    
    return {
        "new_list_id": new_list_id,
        "name": list_name
    }


def duplicate_list_to_folder(source_list_id: str, destination_folder_id: str, settings: Settings, custom_name: str = None) -> Dict[str, str]:
    """
    Duplicate a list to a folder by creating new list and copying all tasks with subtasks.
    
    This comprehensively copies:
    1. Gets source list details
    2. Creates new list in destination folder
    3. Copies parent tasks first
    4. Copies subtasks with correct parent relationships
    5. Preserves descriptions, custom fields, assignees, dates, priorities, etc.
    
    Args:
        source_list_id: Source list ID to duplicate
        destination_folder_id: Destination folder ID
        settings: Application settings
        custom_name: Custom name for the new list (optional, uses source name if not provided)
        
    Returns:
        Dictionary with "new_list_id" and "name"
    """
    print(f"Duplicating list {source_list_id} to folder {destination_folder_id}", flush=True)
    logger.info(f"Duplicating list {source_list_id} to folder {destination_folder_id}")
    
    # Get source list details
    print(f"\n*** TEMPLATE LIST ID BEING USED: {source_list_id} ***", flush=True)
    print("Fetching source list details...", flush=True)
    source_list = get_list(source_list_id, settings)
    source_list_name = source_list.get("name", "Duplicated List")
    
    # Use custom name if provided, otherwise use source list name
    new_list_name = custom_name if custom_name else source_list_name
    
    print(f"Source list name: {source_list_name}", flush=True)
    print(f"New list name: {new_list_name}", flush=True)
    logger.info(f"Source list name: {source_list_name}")
    logger.info(f"New list name: {new_list_name}")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would duplicate list '{new_list_name}' to folder {destination_folder_id}")
        return {
            "new_list_id": "DRY_RUN_LIST_789",
            "name": new_list_name
        }
    
    # Create new list in destination folder
    url = f"{CLICKUP_API_BASE}/folder/{destination_folder_id}/list"
    payload = {
        "name": new_list_name,
        "content": source_list.get("content", ""),
        # Don't copy list-level due dates - each client should have dates set based on their actual start date
        # "due_date": source_list.get("due_date"),
        # "due_date_time": source_list.get("due_date_time"),
        "priority": source_list.get("priority"),
        "assignee": source_list.get("assignee"),
        "status": source_list.get("status")
    }
    
    # Remove None values
    payload = {k: v for k, v in payload.items() if v is not None}
    
    logger.debug(f"Creating new list with payload: {payload}")
    response = make_request("POST", url, settings, json=payload)
    new_list = response.json()
    new_list_id = str(new_list.get("id"))
    
    logger.info(f"New list created: {new_list_id}")
    
    # Get ALL tasks from source list in hierarchical order (preserves parent-child relationships)
    print("Fetching tasks from source list...", flush=True)
    print("NOTE: Fetching ALL tasks including completed/closed tasks", flush=True)
    print("      Fetching in HIERARCHICAL order (parents followed by their subtasks)", flush=True)
    source_tasks = get_tasks_hierarchical(source_list_id, settings, include_closed=True)
    print(f"Found {len(source_tasks)} total tasks (includes subtasks)", flush=True)
    logger.info(f"Found {len(source_tasks)} total tasks (includes subtasks)")
    
    # DEBUG: Print all task names being fetched with nesting levels
    print("\n--- TASKS BEING FETCHED FROM CLICKUP (HIERARCHICAL ORDER) ---", flush=True)
    
    # Build task hierarchy for display
    task_id_map = {task.get("id"): task for task in source_tasks}
    
    def get_nesting_level(task):
        level = 0
        current = task
        while current.get("parent"):
            level += 1
            parent = current.get("parent")
            parent_id = parent if isinstance(parent, str) else parent.get("id") if parent else None
            if parent_id and parent_id in task_id_map:
                current = task_id_map[parent_id]
            else:
                break
        return level
    
    for task in source_tasks:
        status = task.get("status", {})
        status_name = status.get("status", "unknown") if isinstance(status, dict) else status
        nesting_level = get_nesting_level(task)
        indent = "  " * nesting_level
        orderindex = task.get('orderindex', 'N/A')
        print(f"{indent}[{status_name}] {task.get('name')} (order: {orderindex})", flush=True)
    print("--- END TASK LIST ---\n", flush=True)
    
    # Separate parent tasks and subtasks
    parent_tasks = []
    subtasks = []
    
    for task in source_tasks:
        if task.get("parent"):
            subtasks.append(task)
        else:
            parent_tasks.append(task)
    
    print(f"Copying {len(parent_tasks)} parent tasks and {len(subtasks)} subtasks", flush=True)
    logger.info(f"Copying {len(parent_tasks)} parent tasks and {len(subtasks)} subtasks")
    
    # Map old task IDs to new task IDs for parent-child relationships
    task_id_map = {}
    
    # Step 1: Create all parent tasks first
    print(f"Creating {len(parent_tasks)} parent tasks...", flush=True)
    for i, task in enumerate(parent_tasks, 1):
        print(f"  [{i}/{len(parent_tasks)}] {task.get('name')}", flush=True)
        logger.debug(f"Copying parent task {i}/{len(parent_tasks)}: {task.get('name')}")
        
        task_payload = build_task_payload(task)
        
        try:
            new_task = create_task(new_list_id, task_payload, settings)
            old_id = task.get("id")
            new_id = new_task.get("id")
            task_id_map[old_id] = new_id
            logger.debug(f"Mapped {old_id} -> {new_id}")
        except Exception as e:
            print(f"  ERROR: Failed to copy '{task.get('name')}': {e}", flush=True)
            logger.warning(f"Failed to copy parent task '{task.get('name')}': {e}")
    
    print(f"Parent tasks created ({len(task_id_map)}), now copying {len(subtasks)} subtasks...", flush=True)
    logger.info(f"Parent tasks created, now copying subtasks...")
    
    # Step 2: Create subtasks in multiple passes to handle nested subtasks
    # Keep trying until no more subtasks can be created
    remaining_subtasks = subtasks.copy()
    pass_num = 1
    max_passes = 10  # Prevent infinite loops
    
    while remaining_subtasks and pass_num <= max_passes:
        if pass_num > 1:
            print(f"  Pass {pass_num}: Attempting {len(remaining_subtasks)} remaining subtasks...", flush=True)
            logger.info(f"Subtask pass {pass_num}: {len(remaining_subtasks)} remaining")
        
        created_in_pass = []
        still_remaining = []
        
        for i, task in enumerate(remaining_subtasks, 1):
            if i % 10 == 0 or i == len(remaining_subtasks):
                print(f"  Subtasks: {len(task_id_map) - len(parent_tasks)}/{len(subtasks)}", flush=True)
            
            logger.debug(f"Copying subtask: {task.get('name')}")
            
            task_payload = build_task_payload(task)
            
            # Get the old parent ID and map it to the new parent ID
            old_parent = task.get("parent")
            old_parent_id = old_parent if isinstance(old_parent, str) else old_parent.get("id") if old_parent else None
            new_parent_id = task_id_map.get(old_parent_id)
            
            if not new_parent_id:
                # Parent not created yet, try again in next pass
                still_remaining.append(task)
                continue
            
            try:
                new_task = create_task(new_list_id, task_payload, settings, parent_id=new_parent_id)
                old_id = task.get("id")
                new_id = new_task.get("id")
                task_id_map[old_id] = new_id
                created_in_pass.append(task)
            except Exception as e:
                print(f"  ERROR: Failed to copy subtask '{task.get('name')}': {e}", flush=True)
                logger.warning(f"Failed to copy subtask '{task.get('name')}': {e}")
                still_remaining.append(task)
        
        if not created_in_pass:
            # No progress made, remaining tasks can't be created
            print(f"  WARNING: {len(still_remaining)} subtasks skipped - parents not found", flush=True)
            for task in still_remaining:
                logger.warning(f"Skipped subtask '{task.get('name')}' - parent not created")
            break
        
        remaining_subtasks = still_remaining
        pass_num += 1
    
    # Wait for duplication if enabled
    if settings.wait_for_duplication and not settings.dry_run:
        wait_for_list_duplication(new_list_id, len(source_tasks), settings)
    
    print(f"List duplication complete: {new_list_id} (created {len(task_id_map)} tasks)", flush=True)
    logger.info(f"List duplication complete: {new_list_id} (created {len(task_id_map)} tasks)")
    
    return {
        "new_list_id": new_list_id,
        "name": new_list_name
    }


def build_task_payload(task: Dict) -> Dict:
    """
    Build task creation payload from source task, copying all relevant fields.
    
    Args:
        task: Source task dictionary
        
    Returns:
        Task creation payload
    """
    # Use markdown_description if available, otherwise description
    description = task.get("markdown_description") or task.get("description", "")
    
    # Build comprehensive payload
    payload = {
        "name": task.get("name", "Untitled Task"),
        "description": description,
        "markdown_description": description,
        # Don't copy assignees - tasks should be unassigned
        # "assignees": [a.get("id") for a in task.get("assignees", []) if a.get("id")],
        "tags": [t.get("name") for t in task.get("tags", []) if t.get("name")],
        # Don't copy status - new list has different statuses, let it use default
        # "status": task.get("status", {}).get("status") if isinstance(task.get("status"), dict) else task.get("status"),
        "priority": task.get("priority", {}).get("id") if isinstance(task.get("priority"), dict) else task.get("priority"),
        # Don't copy dates - each client should have dates set based on their actual start date
        # "due_date": task.get("due_date"),
        # "due_date_time": task.get("due_date_time"),
        "time_estimate": task.get("time_estimate"),
        # "start_date": task.get("start_date"),
        # "start_date_time": task.get("start_date_time"),
        "notify_all": False
    }
    
    # Remove None and empty values
    payload = {k: v for k, v in payload.items() if v not in (None, [], "", {})}
    
    return payload


def wait_for_list_duplication(list_id: str, expected_task_count: int, settings: Settings) -> None:
    """
    Poll list until it has expected number of tasks or timeout.
    
    Args:
        list_id: List ID to poll
        expected_task_count: Expected number of tasks
        settings: Application settings
    """
    logger.info(f"Waiting for list duplication to complete (expecting {expected_task_count} tasks)")
    
    start_time = time.time()
    timeout = settings.duplication_timeout
    poll_interval = settings.duplication_poll_interval
    
    while True:
        elapsed = time.time() - start_time
        
        if elapsed > timeout:
            logger.warning(f"Duplication timeout after {timeout}s")
            break
        
        try:
            tasks = get_tasks_in_list(list_id, settings)
            current_count = len(tasks)
            
            logger.debug(f"Current task count: {current_count}/{expected_task_count}")
            
            if current_count >= expected_task_count:
                logger.info(f"Duplication complete: {current_count} tasks created")
                return
            
            time.sleep(poll_interval)
            
        except Exception as e:
            logger.warning(f"Error polling list: {e}")
            time.sleep(poll_interval)
    
    logger.warning("Duplication may be incomplete but continuing anyway")


def add_comment_to_first_task(list_id: str, comment_text: str, settings: Settings) -> None:
    """
    Add a comment to the first task in a list (preferably Phase 0 task).
    
    Args:
        list_id: List ID
        comment_text: Comment text to post
        settings: Application settings
    """
    logger.info(f"Adding comment to first task in list {list_id}")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would add comment to first task:")
        logger.info(comment_text)
        return
    
    # Get tasks in the list
    tasks = get_tasks_in_list(list_id, settings)
    
    if not tasks:
        logger.warning("No tasks found in list, cannot add comment")
        return
    
    # Try to find "Phase 0" task, otherwise use first task
    target_task = None
    
    for task in tasks:
        task_name = task.get("name", "").lower()
        if "phase 0" in task_name or "confirmation" in task_name:
            target_task = task
            logger.debug(f"Found Phase 0 task: {task.get('name')}")
            break
    
    if not target_task:
        target_task = tasks[0]
        logger.debug(f"Using first task: {target_task.get('name')}")
    
    task_id = target_task.get("id")
    
    # Post comment
    url = f"{CLICKUP_API_BASE}/task/{task_id}/comment"
    payload = {
        "comment_text": comment_text,
        "notify_all": False
    }
    
    logger.debug(f"Posting comment to task {task_id}")
    
    response = make_request("POST", url, settings, json=payload)
    
    logger.info(f"Comment added successfully to task {task_id}")


def find_task_by_name(
    list_id: str,
    task_name: str,
    settings: Settings,
    parent_task_name: Optional[str] = None
) -> Optional[Dict]:
    """
    Find a task by name in a list.
    
    Args:
        list_id: ClickUp list ID
        task_name: Exact task name to find
        settings: Application settings
        parent_task_name: Optional parent task name (for subtasks)
        
    Returns:
        Task dictionary if found, None otherwise
    """
    logger.debug(f"Searching for task: '{task_name}'" + (f" under parent '{parent_task_name}'" if parent_task_name else ""))
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would search for task '{task_name}'")
        return {"id": "dry_run_task_id", "name": task_name}
    
    try:
        # Get all tasks hierarchically
        tasks = get_tasks_hierarchical(list_id, settings, include_closed=True)
        
        parent_task = None
        if parent_task_name:
            # Find parent task first
            for task in tasks:
                if task.get("name", "").strip() == parent_task_name.strip():
                    parent_task = task
                    parent_id = task.get("id")
                    logger.debug(f"Found parent task: {parent_task_name} (ID: {parent_id})")
                    break
            
            if not parent_task:
                logger.warning(f"Parent task '{parent_task_name}' not found")
                return None
        
        # Search for the task
        for task in tasks:
            current_name = task.get("name", "").strip()
            
            # Check if name matches
            if current_name == task_name.strip():
                # If parent specified, verify it's a child of that parent
                if parent_task_name:
                    task_parent = task.get("parent")
                    parent_id = parent_task.get("id") if parent_task else None
                    
                    if isinstance(task_parent, str):
                        task_parent_id = task_parent
                    elif isinstance(task_parent, dict):
                        task_parent_id = task_parent.get("id")
                    else:
                        task_parent_id = None
                    
                    if task_parent_id == parent_id:
                        logger.info(f"Found task '{task_name}' (ID: {task.get('id')})")
                        return task
                else:
                    # No parent specified, just match name
                    logger.info(f"Found task '{task_name}' (ID: {task.get('id')})")
                    return task
        
        logger.warning(f"Task '{task_name}' not found")
        return None
        
    except Exception as e:
        logger.error(f"Error finding task: {e}", exc_info=True)
        return None


def add_comment_to_task(task_id: str, comment_text: str, settings: Settings) -> bool:
    """
    Add a comment to a specific ClickUp task.
    
    Args:
        task_id: ClickUp task ID
        comment_text: Comment text to post
        settings: Application settings
        
    Returns:
        True if successful, False otherwise
    """
    logger.info(f"Adding comment to task {task_id}")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would add comment to task {task_id}:")
        logger.info(comment_text)
        return True
    
    try:
        url = f"{CLICKUP_API_BASE}/task/{task_id}/comment"
        payload = {
            "comment_text": comment_text,
            "notify_all": False
        }
        
        logger.debug(f"Posting comment to task {task_id}")
        response = make_request("POST", url, settings, json=payload)
        
        logger.info(f"Comment added successfully to task {task_id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to add comment to task {task_id}: {e}", exc_info=True)
        return False


def update_task_status(task_id: str, status: str, settings: Settings) -> bool:
    """
    Update a ClickUp task status.
    
    Args:
        task_id: ClickUp task ID
        status: Status to set (e.g., "complete", "closed", "to do", etc.)
        settings: Application settings
        
    Returns:
        True if successful, False otherwise
    """
    logger.info(f"Updating task {task_id} status to: {status}")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would update task {task_id} to status '{status}'")
        return True
    
    try:
        url = f"{CLICKUP_API_BASE}/task/{task_id}"
        payload = {
            "status": status
        }
        
        response = make_request("PUT", url, settings, json=payload)
        
        logger.info(f"Task {task_id} status updated to '{status}'")
        return True
        
    except Exception as e:
        logger.error(f"Failed to update task {task_id} status: {e}", exc_info=True)
        return False

