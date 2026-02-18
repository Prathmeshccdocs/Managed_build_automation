"""
Google Sheets operations for duplicating Data Warehouse template.
"""
import logging
from typing import Dict, Optional
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Import rate limiters from Phase_1
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from Phase_1.rate_limiter import rate_limit_drive, rate_limit_sheets, with_retry, _drive_limiter, _sheets_limiter

logger = logging.getLogger(__name__)

# Google Sheets API scopes
SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

# For backward compatibility - we'll now load these from settings
TEMPLATE_SHEET_ID = ""


def get_sheets_service(service_account_file: str):
    """
    Create and return Google Sheets API service.
    
    Args:
        service_account_file: Path to service account JSON file
        
    Returns:
        Google Sheets API service instance
    """
    logger.debug(f"Loading service account from: {service_account_file}")
    
    credentials = service_account.Credentials.from_service_account_file(
        service_account_file,
        scopes=SCOPES
    )
    
    service = build('sheets', 'v4', credentials=credentials)
    logger.debug("Google Sheets API service initialized")
    
    return service


def get_drive_service(service_account_file: str):
    """
    Create and return Google Drive API service.
    
    Args:
        service_account_file: Path to service account JSON file
        
    Returns:
        Google Drive API service instance
    """
    logger.debug(f"Loading service account for Drive from: {service_account_file}")
    
    credentials = service_account.Credentials.from_service_account_file(
        service_account_file,
        scopes=SCOPES
    )
    
    service = build('drive', 'v3', credentials=credentials)
    logger.debug("Google Drive API service initialized")
    
    return service


@with_retry(max_retries=3, retry_delay=2.0)
def duplicate_single_template(
    sheet_name: str,
    template_id: str,
    drive_folder_id: str,
    service_account_file: str,
    dry_run: bool = False
) -> Optional[Dict[str, str]]:
    """
    Duplicate a single template sheet with all formatting.
    
    Args:
        sheet_name: Name for the new sheet
        template_id: Template sheet ID to duplicate
        drive_folder_id: Google Drive folder ID to place the sheet
        service_account_file: Path to service account JSON file
        dry_run: If True, skip actual creation
        
    Returns:
        Dictionary with sheet info or None on failure
    """
    logger.info(f"Duplicating sheet: {sheet_name}")
    logger.info(f"Template ID: {template_id}")
    logger.info(f"Destination folder: {drive_folder_id}")
    
    if dry_run:
        logger.info(f"[DRY RUN] Would duplicate sheet '{sheet_name}'")
        return {
            "id": "DRY_RUN_SHEET_ID",
            "name": sheet_name,
            "webViewLink": "https://docs.google.com/spreadsheets/d/DRY_RUN_SHEET_ID/edit",
            "editLink": "https://docs.google.com/spreadsheets/d/DRY_RUN_SHEET_ID/edit"
        }
    
    try:
        # Initialize Drive service only
        drive_service = get_drive_service(service_account_file)
        
        # SIMPLE APPROACH: Copy file directly to Shared Drive folder
        # This works because the folder is in a Shared Drive (shared quota!)
        logger.info("Copying template to Shared Drive folder...")
        print(f"Creating {sheet_name}...", flush=True)
        
        try:
            # Copy file directly using Drive API
            copied_file = drive_service.files().copy(
                fileId=template_id,
                body={
                    'name': sheet_name,
                    'parents': [drive_folder_id]  # Shared Drive folder
                },
                fields='id, name, webViewLink',
                supportsAllDrives=True  # Critical for Shared Drives!
            ).execute()
            
            sheet_id = copied_file.get('id')
            sheet_web_link = copied_file.get('webViewLink')
            
            logger.info(f"Sheet copied successfully: {sheet_id}")
            print(f"  Created: {sheet_id}", flush=True)
            
        except HttpError as e:
            logger.error(f"Failed to copy sheet: {e}")
            raise
        
        # Make the sheet publicly accessible (anyone with link can edit)
        logger.debug("Setting public permissions...")
        
        try:
            # First, add writer permission for anyone with link (rate limited)
            _drive_limiter.wait()
            drive_service.permissions().create(
                fileId=sheet_id,
                body={
                    'type': 'anyone',
                    'role': 'writer',  # Anyone with link can edit
                    'allowFileDiscovery': False
                },
                fields='id',
                supportsAllDrives=True
            ).execute()
            
            logger.info("Public permissions set: Anyone with link can edit")
            
        except HttpError as e:
            logger.warning(f"Could not set public permissions: {e}")
            logger.warning("Sheet may only be accessible to service account")
        
        # Generate edit link
        edit_link = f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit"
        
        return {
            "id": sheet_id,
            "name": sheet_name,
            "webViewLink": sheet_web_link,
            "editLink": edit_link
        }
        
    except HttpError as e:
        logger.error(f"HTTP error duplicating sheet: {e}")
        logger.error(f"Error details: {e.content.decode('utf-8') if e.content else 'No details'}")
        return None
        
    except Exception as e:
        logger.error(f"Unexpected error duplicating sheet: {e}", exc_info=True)
        return None


def duplicate_data_warehouse_sheet(
    client_name: str,
    drive_folder_id: str,
    service_account_file: str,
    settings: any = None,
    dry_run: bool = False
) -> Optional[Dict[str, str]]:
    """
    Duplicate BOTH template sheets for a client.
    
    Duplicates:
    1. Data Warehouse (6 tabs)
    2. Official Appointment Tracker (1 tab)
    
    Args:
        client_name: Client name for sheet titles
        drive_folder_id: Google Drive folder ID
        service_account_file: Path to service account JSON file
        dry_run: If True, skip actual creation
        
    Returns:
        Dictionary with info about both sheets, or None if both failed
    """
    logger.info(f"=" * 60)
    logger.info(f"Duplicating sheets for: {client_name}")
    logger.info(f"=" * 60)
    print("\n" + "=" * 80, flush=True)
    print(f"Duplicating sheets for: {client_name}", flush=True)
    print("=" * 80, flush=True)
    
    results = {}
    
    # Sheet 1: Data Warehouse
    sheet1_name = f"{client_name} - Data Warehouse"
    logger.info("Sheet 1/2: Data Warehouse")
    print("\nSheet 1/2: Data Warehouse", flush=True)
    
    # Use settings if provided, otherwise fallback to empty strings
    dw_template_id = settings.data_warehouse_template_id if settings else ""
    at_template_id = settings.appointment_tracker_template_id if settings else ""

    sheet1_result = duplicate_single_template(
        sheet_name=sheet1_name,
        template_id=dw_template_id,
        drive_folder_id=drive_folder_id,
        service_account_file=service_account_file,
        dry_run=dry_run
    )
    
    if sheet1_result:
        results['data_warehouse'] = sheet1_result
        logger.info(f"Data Warehouse created: {sheet1_result['id']}")
        print(f"SUCCESS: Data Warehouse created\n", flush=True)
    else:
        logger.error("Failed to create Data Warehouse")
        print("FAILED: Could not create Data Warehouse\n", flush=True)
    
    # Sheet 2: Appointment Tracker
    sheet2_name = f"{client_name} - Official Appointment Tracker"
    logger.info("Sheet 2/2: Appointment Tracker")
    print("Sheet 2/2: Appointment Tracker", flush=True)
    
    sheet2_result = duplicate_single_template(
        sheet_name=sheet2_name,
        template_id=at_template_id,
        drive_folder_id=drive_folder_id,
        service_account_file=service_account_file,
        dry_run=dry_run
    )
    
    if sheet2_result:
        results['appointment_tracker'] = sheet2_result
        logger.info(f"Appointment Tracker created: {sheet2_result['id']}")
        print(f"SUCCESS: Appointment Tracker created\n", flush=True)
    else:
        logger.error("Failed to create Appointment Tracker")
        print("FAILED: Could not create Appointment Tracker\n", flush=True)
    
    # Return results
    if results:
        # Return primary sheet info for backward compatibility
        # But include both in the response
        primary_result = results.get('data_warehouse') or results.get('appointment_tracker')
        if primary_result:
            primary_result['all_sheets'] = results
            
            logger.info("=" * 60)
            logger.info(f"Created {len(results)}/2 sheets successfully")
            logger.info("=" * 60)
            print("=" * 80, flush=True)
            print(f"Phase 2 Result: Created {len(results)}/2 sheets", flush=True)
            print("=" * 80, flush=True)
            
            return primary_result
    
    logger.error("Both sheets failed to create")
    return None


def verify_template_access(service_account_file: str, settings: any = None) -> bool:
    """
    Verify that service account has access to template sheet.
    
    Args:
        service_account_file: Path to service account JSON file
        
    Returns:
        True if access is confirmed, False otherwise
    """
    logger.debug("Verifying template access...")
    
    try:
        sheets_service = get_sheets_service(service_account_file)
        
        # Try to get template spreadsheet metadata
        dw_template_id = settings.data_warehouse_template_id if settings else ""
        spreadsheet = sheets_service.spreadsheets().get(
            spreadsheetId=dw_template_id
        ).execute()
        
        template_name = spreadsheet.get('properties', {}).get('title', 'Unknown')
        sheet_count = len(spreadsheet.get('sheets', []))
        
        logger.info(f"Template access verified: '{template_name}' ({sheet_count} sheets)")
        return True
        
    except HttpError as e:
        logger.error(f"Cannot access template sheet: {e}")
        return False
        
    except Exception as e:
        logger.error(f"Error verifying template access: {e}")
        return False

