"""
FastAPI webhook service for Managed CC Build - Phase 0 automation.
"""
import logging
import os
import requests
import threading
from typing import Any, Dict
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, HTMLResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware

from Phase_1.settings import get_settings, print_startup_config
from Phase_1 import normalize, naming, drive, clickup
from Phase_1.oauth import OAuth2TokenManager
from Phase_2 import main as phase2_main

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

logger = logging.getLogger(__name__)

# Initialize settings
settings = get_settings()

# Create FastAPI app
app = FastAPI(
    title="Managed CC Build - Phase 0 Webhook",
    description="Webhook service for GoHighLevel form submissions",
    version="1.0.0"
)

# Add CORS middleware to allow requests from anywhere (must be first)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """Print configuration on startup."""
    print_startup_config(settings)
    
    # Configure rate limiters based on settings
    from Phase_1 import rate_limiter
    rate_limiter.configure_rate_limits(
        drive_delay=settings.drive_api_delay,
        sheets_delay=settings.sheets_api_delay,
        clickup_delay=settings.clickup_api_delay
    )
    
    logger.info("Service started successfully")
    print("\n" + "=" * 80, flush=True)
    print("SERVER IS READY - Waiting for webhooks...", flush=True)
    print("=" * 80 + "\n", flush=True)


# Removed middleware - was causing delays


@app.get("/healthz")
async def healthz():
    """Health check endpoint."""
    return {"ok": True}


@app.get("/oauth/authorize")
async def oauth_authorize():
    """
    Start OAuth2 authorization flow.
    Redirects user to ClickUp authorization page.
    """
    if not settings.clickup_client_id:
        raise HTTPException(status_code=400, detail="OAuth2 not configured. Set CLICKUP_CLIENT_ID in .env")
    
    token_manager = OAuth2TokenManager(settings)
    auth_url = token_manager.get_authorization_url()
    
    logger.info(f"Redirecting to ClickUp authorization: {auth_url}")
    return RedirectResponse(url=auth_url)


@app.get("/oauth/callback")
async def oauth_callback(code: str = None, error: str = None):
    """
    OAuth2 callback endpoint.
    ClickUp redirects here after user authorizes the app.
    """
    if error:
        logger.error(f"OAuth authorization error: {error}")
        return HTMLResponse(
            content=f"""
            <html>
                <head><title>Authorization Failed</title></head>
                <body>
                    <h1>Authorization Failed</h1>
                    <p>Error: {error}</p>
                    <p><a href="/oauth/status">Check OAuth Status</a></p>
                </body>
            </html>
            """,
            status_code=400
        )
    
    if not code:
        raise HTTPException(status_code=400, detail="No authorization code provided")
    
    token_manager = OAuth2TokenManager(settings)
    token_data = token_manager.exchange_code_for_token(code)
    
    if token_data:
        logger.info("OAuth2 authorization successful!")
        return HTMLResponse(
            content="""
            <html>
                <head><title>Authorization Successful</title></head>
                <body>
                    <h1>Authorization Successful!</h1>
                    <p>Your ClickUp account has been successfully connected.</p>
                    <p>You can close this window and return to the application.</p>
                    <p><a href="/oauth/status">Check OAuth Status</a></p>
                </body>
            </html>
            """
        )
    else:
        return HTMLResponse(
            content="""
            <html>
                <head><title>Token Exchange Failed</title></head>
                <body>
                    <h1>Token Exchange Failed</h1>
                    <p>Could not exchange authorization code for access token.</p>
                    <p>Check the server logs for details.</p>
                    <p><a href="/oauth/authorize">Try Again</a></p>
                </body>
            </html>
            """,
            status_code=500
        )


@app.get("/oauth/status")
async def oauth_status():
    """Check OAuth2 token status."""
    if not settings.clickup_client_id:
        return {
            "configured": False,
            "message": "OAuth2 not configured. Set CLICKUP_CLIENT_ID and CLICKUP_CLIENT_SECRET in .env"
        }
    
    token_manager = OAuth2TokenManager(settings)
    has_token = token_manager.has_valid_token()
    
    if has_token:
        return {
            "configured": True,
            "authorized": True,
            "message": "OAuth2 is configured and you have a valid access token",
            "token_file": settings.oauth_token_file
        }
    else:
        return {
            "configured": True,
            "authorized": False,
            "message": "OAuth2 is configured but not authorized yet",
            "authorize_url": "/oauth/authorize"
        }


@app.get("/test")
async def test_logging():
    """Test endpoint to verify server is responding."""
    print("[TEST] Endpoint hit", flush=True)
    return {"ok": True, "message": "Server is responding"}


@app.post("/test-instant")
async def test_instant():
    """Test instant response."""
    print("[TEST-INSTANT] Hit", flush=True)
    return {"ok": True}


def process_webhook_background(body: bytes):
    """Process webhook in background thread to avoid timeout."""
    try:
        # Parse JSON from body
        import json
        payload = json.loads(body)
        
        # SAVE WEBHOOK PAYLOAD TO FILE FOR DEBUGGING
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        payload_file = f"webhook_test_captures/payload_{timestamp}.json"
        os.makedirs("webhook_test_captures", exist_ok=True)
        with open(payload_file, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        logger.info(f"Webhook payload saved to: {payload_file}")
        print(f"[DEBUG] Webhook payload saved to: {payload_file}", flush=True)
        
        # Force output to console immediately
        print("\n" + "=" * 80, flush=True)
        print("BACKGROUND PROCESSING STARTED", flush=True)
        print("=" * 80, flush=True)
        print(f"Payload keys: {list(payload.keys())[:10]}...", flush=True)
        logger.info("=" * 60)
        logger.info("BACKGROUND PROCESSING STARTED")
        logger.info("=" * 60)
        logger.info(f"Payload keys: {list(payload.keys())}")
        
        # Step 1: Normalize payload
        print("Step 1: Normalizing payload", flush=True)
        logger.info("Step 1: Normalizing payload")
        canon = normalize.map_payload_to_canonical(payload)
        
        # LOG EXTRACTED FIELDS FOR DEBUGGING
        print(f"[DEBUG] Extracted from webhook:", flush=True)
        print(f"  client_name: '{canon.get('client_name', 'N/A')}'", flush=True)
        print(f"  company_name: '{canon.get('company_name', 'N/A')}'", flush=True)
        print(f"  email: '{canon.get('email', 'N/A')}'", flush=True)
        print(f"  payment_received: {canon.get('payment_received', False)}", flush=True)
        print(f"  contract_signed: {canon.get('contract_signed', False)}", flush=True)
        print(f"  invoice_file_url: '{canon.get('invoice_file_url', 'N/A')}'", flush=True)
        print(f"  contract_file_url: '{canon.get('contract_file_url', 'N/A')}'", flush=True)
        logger.info(f"Extracted client_name: '{canon.get('client_name', 'N/A')}'")
        logger.info(f"Extracted company_name: '{canon.get('company_name', 'N/A')}'")
        logger.info(f"Extracted email: '{canon.get('email', 'N/A')}'")
        logger.info(f"Extracted payment_received: {canon.get('payment_received', False)}")
        logger.info(f"Extracted contract_signed: {canon.get('contract_signed', False)}")
        
        # LOG ALL RADIO/BOOLEAN FIELDS IN PAYLOAD FOR DEBUGGING
        print(f"[DEBUG] Checking for Radio fields in payload:", flush=True)
        for key in payload.keys():
            if 'radio' in key.lower() or 'payment' in key.lower() or 'contract' in key.lower() or 'signed' in key.lower():
                print(f"  {key}: '{payload[key]}'", flush=True)
        
        # Step 2: Build title
        print("Step 2: Building title", flush=True)
        logger.info("Step 2: Building title")
        
        # Build title without timestamp
        title = naming.build_title(
            canon["client_name"],
            canon["company_name"],
            canon["call_center_type"]
        )
        
        print(f"Title: {title}", flush=True)
        logger.info(f"Title: {title}")
        
        # Step 3: Create Google Drive folder
        print("Step 3: Creating Google Drive folder", flush=True)
        logger.info("Step 3: Creating Google Drive folder")
        drive_folder = drive.create_client_folder(title, settings)
        print(f"Drive folder created: {drive_folder['id']}", flush=True)
        logger.info(f"Drive folder created: {drive_folder['id']}")
        
        # Step 4: Add domain permissions
        print("Step 4: Adding domain permissions", flush=True)
        logger.info("Step 4: Adding domain permissions")
        drive.maybe_add_domain_permission(drive_folder["id"], settings)
        
        # Step 5: Get ClickUp folder (use existing or create new)
        if settings.clickup_folder_id:
            print(f"Step 5: Using existing ClickUp folder: {settings.clickup_folder_id}", flush=True)
            logger.info(f"Using existing ClickUp folder: {settings.clickup_folder_id}")
            folder_id = settings.clickup_folder_id
        else:
            print("Step 5: Ensuring ClickUp space", flush=True)
            logger.info("Step 5: Ensuring ClickUp space")
            space_id = clickup.ensure_space_id(settings.template_list_id, settings)
            print(f"Space ID: {space_id}", flush=True)
            logger.info(f"Space ID: {space_id}")
            
            print("Step 6: Creating ClickUp folder", flush=True)
            logger.info("Step 6: Creating ClickUp folder")
            cu_folder = clickup.create_folder_in_space(space_id, title, settings)
            print(f"ClickUp folder created: {cu_folder['id']}", flush=True)
            logger.info(f"ClickUp folder created: {cu_folder['id']}")
            folder_id = cu_folder["id"]
        
        # Step 7: Create/duplicate list based on settings
        if settings.use_template_json:
            print("Step 7: Creating list from JSON template", flush=True)
            logger.info("Step 7: Creating list from JSON template")
            new_list = clickup.create_list_from_template(
                folder_id,
                title,
                settings.template_json_file,
                settings
            )
        else:
            print("Step 7: Duplicating list from ClickUp", flush=True)
            logger.info("Step 7: Duplicating list from ClickUp")
            new_list = clickup.duplicate_list_to_folder(
                settings.template_list_id,
                folder_id,
                settings,
                custom_name=title
            )
        print(f"List duplicated: {new_list['new_list_id']}", flush=True)
        logger.info(f"List duplicated: {new_list['new_list_id']}")
        
        # Step 8: Upload contract and invoice files to Drive and add links to ClickUp tasks
        print("Step 8: Processing contract and invoice files", flush=True)
        logger.info("Step 8: Processing contract and invoice files")
        
        # Extract file URLs, metadata, and contract status
        contract_url = canon.get("contract_file_url", "")
        invoice_url = canon.get("invoice_file_url", "")
        contract_metadata = canon.get("contract_metadata")
        invoice_metadata = canon.get("invoice_metadata")
        contract_signed = canon.get("contract_signed", False)
        payment_received = canon.get("payment_received", False)
        client_name_clean = canon.get("client_name", "Client").replace("/", "-").replace("\\", "-")
        
        # Check contract signed status
        if contract_signed:
            # Contract is signed - upload contract file if present
            if contract_url:
                print(f"Uploading contract file...", flush=True)
                logger.info(f"Contract file URL: {contract_url}")
                
                # Start with a default extension - drive.py will AUTO-CORRECT during download
                file_ext = ".pdf"  # Default - will be auto-corrected by upload_file_to_drive()
                
                # If GHL provided metadata, use that (signature fields have this)
                if contract_metadata and 'originalname' in contract_metadata:
                    original_name = contract_metadata['originalname']
                    if '.' in original_name:
                        file_ext = "." + original_name.split('.')[-1].lower()
                        logger.info(f"Using extension from GHL metadata: {file_ext} (original: {original_name})")
                        print(f"  GHL original filename: {original_name}", flush=True)
                elif contract_metadata and 'mimetype' in contract_metadata:
                    mimetype = contract_metadata['mimetype'].lower()
                    mime_to_ext = {
                        'image/png': '.png',
                        'image/jpeg': '.jpg',
                        'image/jpg': '.jpg',
                        'image/gif': '.gif',
                        'application/pdf': '.pdf',
                        'text/plain': '.txt'
                    }
                    file_ext = mime_to_ext.get(mimetype, '.pdf')
                    logger.info(f"Using extension from GHL mimetype: {file_ext}")
                
                contract_file_name = f"{client_name_clean}_Contract{file_ext}"
                print(f"  Initial filename: {contract_file_name}", flush=True)
                print(f"  (Will auto-detect actual format during download)", flush=True)
                contract_drive_file = drive.upload_file_to_drive(
                    contract_url,
                    contract_file_name,
                    drive_folder["id"],
                    settings
                )
                
                if contract_drive_file:
                    # Find the contract task and add comment
                    contract_task = clickup.find_task_by_name(
                        new_list["new_list_id"],
                        "Ensure Both Parties Have Signed Contract",
                        settings,
                        parent_task_name="Phase 0 - Confirmation to start"
                    )
                    
                    if contract_task:
                        comment_text = f"Contract file uploaded to Google Drive:\n{contract_drive_file['webViewLink']}"
                        clickup.add_comment_to_task(contract_task["id"], comment_text, settings)
                        print(f"Contract file link added to ClickUp task", flush=True)
                        logger.info(f"Contract file link added to task {contract_task['id']}")
                        
                        # AUTO-CLOSE TASK: File uploaded AND Contract Signed = Yes
                        print(f"  Marking task as Complete...", flush=True)
                        task_closed = clickup.update_task_status(contract_task["id"], "complete", settings)
                        if task_closed:
                            print(f"  [OK] Task 'Ensure Both Parties Have Signed Contract' marked as Complete", flush=True)
                            logger.info(f"Task {contract_task['id']} marked as complete")
                        else:
                            print(f"  [WARNING] Could not mark task as complete", flush=True)
                            logger.warning(f"Failed to mark task {contract_task['id']} as complete")
                    else:
                        logger.warning("Contract task 'Ensure Both Parties Have Signed Contract' not found")
                else:
                    logger.warning("Failed to upload contract file to Drive")
            else:
                print("No contract file URL found, skipping", flush=True)
                logger.info("No contract file URL in payload")
        else:
            # Contract NOT signed - add follow-up comment instead of uploading
            print("Contract not signed - adding follow-up comment", flush=True)
            logger.info("Contract not signed - adding follow-up comment")
            
            # Find the follow-up task
            followup_task = clickup.find_task_by_name(
                new_list["new_list_id"],
                "Follow up with unsigned clients",
                settings,
                parent_task_name="Phase 0 - Confirmation to start"
            )
            
            if followup_task:
                comment_text = "Client submitted form without signed contract.\nFollow-up required."
                clickup.add_comment_to_task(followup_task["id"], comment_text, settings)
                print(f"Follow-up comment added to ClickUp task", flush=True)
                logger.info(f"Follow-up comment added to task {followup_task['id']}")
            else:
                logger.warning("Follow-up task 'Follow up with unsigned clients' not found")
            
            # Skip contract file upload
            print("Skipping contract file upload (contract not signed)", flush=True)
            logger.info("Skipping contract file upload (contract not signed)")
        
        # Upload invoice file if present
        if invoice_url:
            print(f"Uploading invoice file...", flush=True)
            logger.info(f"Invoice file URL: {invoice_url}")
            
            # Start with a default extension - drive.py will AUTO-CORRECT during download
            file_ext = ".pdf"  # Default - will be auto-corrected by upload_file_to_drive()
            
            # If GHL provided metadata, use that (signature fields have this)
            if invoice_metadata and 'originalname' in invoice_metadata:
                original_name = invoice_metadata['originalname']
                if '.' in original_name:
                    file_ext = "." + original_name.split('.')[-1].lower()
                    logger.info(f"Using extension from GHL metadata: {file_ext} (original: {original_name})")
                    print(f"  GHL original filename: {original_name}", flush=True)
            elif invoice_metadata and 'mimetype' in invoice_metadata:
                mimetype = invoice_metadata['mimetype'].lower()
                mime_to_ext = {
                    'image/png': '.png',
                    'image/jpeg': '.jpg',
                    'image/jpg': '.jpg',
                    'image/gif': '.gif',
                    'application/pdf': '.pdf',
                    'text/plain': '.txt'
                }
                file_ext = mime_to_ext.get(mimetype, '.pdf')
                logger.info(f"Using extension from GHL mimetype: {file_ext}")
            
            invoice_file_name = f"{client_name_clean}_Invoice{file_ext}"
            print(f"  Initial filename: {invoice_file_name}", flush=True)
            print(f"  (Will auto-detect actual format during download)", flush=True)
            invoice_drive_file = drive.upload_file_to_drive(
                invoice_url,
                invoice_file_name,
                drive_folder["id"],
                settings
            )
            
            if invoice_drive_file:
                # Find the invoice task and add comment
                invoice_task = clickup.find_task_by_name(
                    new_list["new_list_id"],
                    "Issue Payment Invoice",
                    settings,
                    parent_task_name="Phase 0 - Confirmation to start"
                )
                
                if invoice_task:
                    comment_text = f"Invoice file uploaded to Google Drive:\n{invoice_drive_file['webViewLink']}"
                    clickup.add_comment_to_task(invoice_task["id"], comment_text, settings)
                    print(f"Invoice file link added to ClickUp task", flush=True)
                    logger.info(f"Invoice file link added to task {invoice_task['id']}")
                    
                    # AUTO-CLOSE TASK: File uploaded AND Payment Received = Yes
                    if payment_received:
                        print(f"  Marking task as Complete...", flush=True)
                        task_closed = clickup.update_task_status(invoice_task["id"], "complete", settings)
                        if task_closed:
                            print(f"  [OK] Task 'Issue Payment Invoice' marked as Complete", flush=True)
                            logger.info(f"Task {invoice_task['id']} marked as complete")
                        else:
                            print(f"  [WARNING] Could not mark task as complete", flush=True)
                            logger.warning(f"Failed to mark task {invoice_task['id']} as complete")
                    else:
                        print(f"  [INFO] Task left OPEN (Payment Received = False)", flush=True)
                        logger.info(f"Task {invoice_task['id']} left open - payment not received")
                else:
                    logger.warning("Invoice task 'Issue Payment Invoice' not found")
            else:
                logger.warning("Failed to upload invoice file to Drive")
        else:
            print("No invoice file URL found, skipping", flush=True)
            logger.info("No invoice file URL in payload")
        
        # Step 9: Build summary comment
        print("Step 9: Building summary comment", flush=True)
        logger.info("Step 9: Building summary comment")
        comment_text = build_summary_comment(canon, drive_folder)
        
        # Step 10: Add comment to first task
        print("Step 10: Adding comment to Phase 0 task", flush=True)
        logger.info("Step 10: Adding comment to Phase 0 task")
        clickup.add_comment_to_first_task(
            new_list["new_list_id"],
            comment_text,
            settings
        )
        
        # Step 11: Calculate acceptance status
        print("Step 11: Calculating acceptance status", flush=True)
        logger.info("Step 11: Calculating acceptance status")
        accepted = bool(
            canon["payment_received"] and
            canon["contract_signed"] and
            canon["invoice_file_url"] and
            canon["contract_file_url"]
        )
        print(f"Accepted: {accepted}", flush=True)
        logger.info(f"Accepted: {accepted}")
        
        # Step 12: Run Phase 2 - Duplicate Data Warehouse sheet and create ClickUp task
        print("\n" + "=" * 80, flush=True)
        print("STARTING PHASE 2: DATA WAREHOUSE SHEET DUPLICATION & CLICKUP TASK", flush=True)
        print("=" * 80, flush=True)
        logger.info("=" * 60)
        logger.info("STARTING PHASE 2")
        logger.info("=" * 60)
        
        phase2_results = None
        try:
            # Build ClickUp list URL
            clickup_list_url = f"https://app.clickup.com/{settings.clickup_space_id}/v/l/{new_list['new_list_id']}"
            
            phase2_results = phase2_main.process_phase_2(
                client_name=title,
                company_name=canon["company_name"] or canon["client_name"],  # Use company name, fallback to client name
                client_email=canon["email"],
                drive_folder_id=drive_folder["id"],
                drive_folder_link=drive_folder.get("webViewLink", ""),
                clickup_list_id=new_list["new_list_id"],
                clickup_list_link=clickup_list_url,
                service_account_file=settings.google_service_account_json,
                settings=settings,
                dry_run=settings.dry_run
            )
            
            if phase2_results:
                print(f"\nPhase 2 Success: Completed", flush=True)
                logger.info(f"Phase 2 Success: Completed")
            else:
                print(f"\nPhase 2 Failed: Could not complete all steps", flush=True)
                print("NOTE: Phase 1 completed successfully, but Phase 2 had failures", flush=True)
                logger.warning("Phase 2 had failures but Phase 1 succeeded")
        except Exception as e:
            print(f"\nPhase 2 Error: {e}", flush=True)
            print("NOTE: Phase 1 completed successfully, but Phase 2 had an error", flush=True)
            logger.error(f"Phase 2 error: {e}", exc_info=True)
        
        # Step 12: Run Phase CRM - Send Onboarding Email (ALWAYS runs, even if Phase 2 failed)
        print("\n" + "=" * 80, flush=True)
        print("STARTING PHASE CRM: CLIENT ONBOARDING EMAIL", flush=True)
        print("=" * 80, flush=True)
        logger.info("=" * 60)
        logger.info("STARTING PHASE CRM")
        logger.info("=" * 60)
        
        phase_crm_results = None
        try:
            from phase_crm import main as phase_crm_main
            
            phase_crm_results = phase_crm_main.process_phase_crm(
                client_name=canon["client_name"],
                company_name=canon["company_name"] or canon["client_name"],
                client_email=canon["email"],
                token_file=settings.crm_token_file,
                sender_email=settings.email_sender_address or "notification@ccdocs.com",
                dry_run=settings.dry_run
            )
            
            if phase_crm_results:
                print(f"\nPhase CRM Success: Onboarding email sent!", flush=True)
                logger.info(f"Phase CRM Success: Onboarding email sent")
            else:
                print(f"\nPhase CRM Failed: Could not send onboarding email", flush=True)
                print("NOTE: Phase 1 & 2 status unaffected - Phase CRM is non-blocking", flush=True)
                logger.warning("Phase CRM failed but automation continues")
        except Exception as e:
            print(f"\nPhase CRM Error: {e}", flush=True)
            print("NOTE: Phase 1 & 2 status unaffected - Phase CRM is non-blocking", flush=True)
            logger.error(f"Phase CRM error: {e}", exc_info=True)
        
        # Simple status summary
        print("\n" + "=" * 80, flush=True)
        print("AUTOMATION COMPLETE - STATUS SUMMARY", flush=True)
        print("=" * 80, flush=True)
        print(f"Client: {canon['client_name']}", flush=True)
        print(f"Company: {canon.get('company_name', 'N/A')}", flush=True)
        print("-" * 80, flush=True)
        
        # Phase 1 - Always succeeds if we reach here
        print("PHASE 1: Initial Setup", flush=True)
        print("  Drive Folder ........... SUCCESS", flush=True)
        print("  ClickUp Folder ......... SUCCESS", flush=True)
        print("  ClickUp List ........... SUCCESS", flush=True)
        
        # Phase 2 - Check each component
        print("\nPHASE 2: Data & Communication", flush=True)
        if phase2_results:
            # Sheets - DISABLED
            print("  Data Warehouse ......... SKIPPED (disabled)", flush=True)
            
            # ClickUp Task
            if phase2_results.get('clickup_task'):
                print("  ClickUp Task ........... SUCCESS", flush=True)
            else:
                print("  ClickUp Task ........... FAILED", flush=True)
            
            # Slack
            slack_result = phase2_results.get('slack')
            if slack_result:
                if slack_result.get('channel_created') and slack_result.get('members_added') and slack_result.get('message_sent'):
                    print("  Slack Channel .......... SUCCESS", flush=True)
                elif slack_result.get('channel_created'):
                    print("  Slack Channel .......... PARTIAL (channel created, members/message failed)", flush=True)
                else:
                    print("  Slack Channel .......... FAILED", flush=True)
            else:
                print("  Slack Channel .......... SKIPPED", flush=True)
            
            # Email
            email_result = phase2_results.get('email')
            if email_result:
                if email_result.get('sent'):
                    print("  Welcome Email .......... SUCCESS", flush=True)
                else:
                    print("  Welcome Email .......... FAILED", flush=True)
            else:
                print("  Welcome Email .......... SKIPPED", flush=True)
        else:
            print("  All Components ......... FAILED", flush=True)
        
        # Phase CRM
        print("\nPHASE CRM: Client Onboarding", flush=True)
        if phase_crm_results and phase_crm_results.get('email', {}).get('sent'):
            print("  Onboarding Email ....... SUCCESS", flush=True)
        else:
            print("  Onboarding Email ....... FAILED", flush=True)
        
        # Overall status
        print("\n" + "=" * 80, flush=True)
        phase1_ok = True  # Always true if we reach here
        phase2_ok = bool(phase2_results and phase2_results.get('clickup_task'))  # Only check ClickUp task (sheets disabled)
        phase_crm_ok = bool(phase_crm_results and phase_crm_results.get('email', {}).get('sent'))
        
        if phase1_ok and phase2_ok and phase_crm_ok:
            print("OVERALL STATUS: ALL PHASES COMPLETED SUCCESSFULLY", flush=True)
            logger.info("All phases completed successfully")
        elif phase1_ok and phase2_ok:
            print("OVERALL STATUS: CORE AUTOMATION SUCCESSFUL (Phase CRM had issues)", flush=True)
            logger.info("Core automation successful, Phase CRM had issues")
        elif phase1_ok:
            print("OVERALL STATUS: PARTIAL SUCCESS (Phase 1 only)", flush=True)
            logger.warning("Only Phase 1 completed successfully")
        else:
            print("OVERALL STATUS: AUTOMATION FAILED", flush=True)
            logger.error("Automation failed")
        
        print("=" * 80, flush=True)
        logger.info("Webhook processing completed")
        logger.info("=" * 60)
        
    except Exception as e:
        print("\n" + "=" * 80, flush=True)
        print(f"ERROR PROCESSING WEBHOOK (background): {e}", flush=True)
        print(f"Error type: {type(e).__name__}", flush=True)
        import traceback
        print("Full traceback:", flush=True)
        print(traceback.format_exc(), flush=True)
        print("=" * 80, flush=True)
        logger.error("=" * 60)
        logger.error(f"Error processing webhook (background): {e}", exc_info=True)
        logger.error("=" * 60)


def process_onboarding_webhook_background(body: bytes):
    """Process onboarding form webhook in background thread to avoid timeout."""
    try:
        # Parse JSON from body
        import json
        payload = json.loads(body)
        
        # Force output to console immediately
        print("\n" + "=" * 80, flush=True)
        print("ONBOARDING FORM PROCESSING STARTED", flush=True)
        print("=" * 80, flush=True)
        logger.info("=" * 60)
        logger.info("ONBOARDING FORM PROCESSING STARTED")
        logger.info("=" * 60)
        
        # Step 1: Parse onboarding form payload
        print("Step 1: Parsing onboarding form payload", flush=True)
        logger.info("Step 1: Parsing onboarding form payload")
        
        from Phase_3 import webhook_handler
        parsed_data = webhook_handler.parse_onboarding_form_payload(payload)
        
        if not parsed_data:
            print("ERROR: Failed to parse onboarding form payload", flush=True)
            logger.error("Failed to parse onboarding form payload")
            return
        
        client_name = parsed_data['client_name']
        company_name = parsed_data['company_name']
        client_email = parsed_data['client_email']
        time_slots = parsed_data['time_slots']
        
        print(f"SUCCESS: Parsed onboarding form", flush=True)
        logger.info(f"Parsed form for {client_name} ({company_name})")
        
        # Step 2: Schedule recurring CS Manager meeting
        print("\nStep 2: Scheduling recurring CS Manager meeting", flush=True)
        logger.info("Step 2: Scheduling recurring CS Manager meeting")
        
        from Phase_3 import main as phase3_main
        
        phase3_result = phase3_main.process_phase_3(
            client_name=client_name,
            company_name=company_name,
            client_email=client_email,
            client_time_slots=time_slots,
            service_account_file=settings.google_service_account_json,
            settings=settings,
            dry_run=False
        )
        
        # Simple status summary for Phase 3
        print("\n" + "=" * 80, flush=True)
        print("PHASE 3 COMPLETE - STATUS SUMMARY", flush=True)
        print("=" * 80, flush=True)
        print(f"Client: {client_name}", flush=True)
        print(f"Company: {company_name}", flush=True)
        print("-" * 80, flush=True)
        
        if phase3_result:
            print("PHASE 3: Meeting Scheduling", flush=True)
            print("  Parse Form ............. SUCCESS", flush=True)
            print("  Match CSM Availability . SUCCESS", flush=True)
            print("  Schedule Meeting ....... SUCCESS", flush=True)
            
            # Show meeting details
            if 'matched_slot' in phase3_result:
                matched = phase3_result['matched_slot']
                print(f"\nMeeting Details:", flush=True)
                print(f"  CS Manager: {matched.get('cs_manager', 'N/A')}", flush=True)
                print(f"  Day: {matched.get('matched_day', 'N/A')}", flush=True)
                print(f"  Time: {matched.get('matched_time_range', 'N/A')}", flush=True)
            
            print("\n" + "=" * 80, flush=True)
            print("OVERALL STATUS: MEETING SCHEDULED SUCCESSFULLY", flush=True)
            print("=" * 80, flush=True)
            logger.info("Phase 3 completed successfully")
        else:
            print("PHASE 3: Meeting Scheduling", flush=True)
            print("  Parse Form ............. SUCCESS", flush=True)
            print("  Match CSM Availability . FAILED", flush=True)
            print("  Schedule Meeting ....... FAILED", flush=True)
            
            print("\n" + "=" * 80, flush=True)
            print("OVERALL STATUS: MEETING SCHEDULING FAILED", flush=True)
            print("=" * 80, flush=True)
            logger.error("Phase 3 failed")
    
    except Exception as e:
        print(f"\nERROR processing onboarding form: {e}", flush=True)
        print("=" * 80, flush=True)
        print("ONBOARDING FORM PROCESSING FAILED WITH EXCEPTION", flush=True)
        print("=" * 80, flush=True)
        
        logger.error("=" * 60)
        logger.error(f"Error processing onboarding form (background): {e}", exc_info=True)
        logger.error("=" * 60)


@app.post("/webhooks/ghl/form")
async def ghl_form_webhook(request: Request):
    """
    Handle GoHighLevel form submission webhook.
    
    Returns IMMEDIATELY with 200 OK. Processing happens after response is sent.
    """
    # Get body - MUST be fast
    body = await request.body()
    
    # Return OK IMMEDIATELY - don't wait for anything
    response = JSONResponse(
        content={"ok": True, "status": "processing"},
        status_code=200
    )
    
    # Log AFTER creating response
    print(f"\n[WEBHOOK] Received {len(body)} bytes - Returning 200", flush=True)
    
    # Start background thread AFTER response object is created
    threading.Thread(
        target=process_webhook_background,
        args=(body,),
        daemon=True
    ).start()
    
    return response


@app.post("/webhooks/ghl/onboarding-form")
async def ghl_onboarding_form_webhook(request: Request):
    """
    Handle GoHighLevel onboarding form submission webhook.
    
    Triggered when client submits Sarthak's onboarding form with preferred meeting times.
    Schedules recurring weekly CS Manager meeting based on client preferences.
    
    Returns IMMEDIATELY with 200 OK. Processing happens after response is sent.
    """
    # Get body - MUST be fast
    body = await request.body()
    
    # Return OK IMMEDIATELY - don't wait for anything
    response = JSONResponse(
        content={"ok": True, "status": "processing_onboarding"},
        status_code=200
    )
    
    # Log AFTER creating response
    print(f"\n[ONBOARDING WEBHOOK] Received {len(body)} bytes - Returning 200", flush=True)
    
    # Start background thread AFTER response object is created
    threading.Thread(
        target=process_onboarding_webhook_background,
        args=(body,),
        daemon=True
    ).start()
    
    return response


def build_summary_comment(canon: Dict[str, Any], drive_folder: Dict[str, str]) -> str:
    """
    Build the summary comment for Phase 0 task.
    
    Args:
        canon: Canonical data dictionary
        drive_folder: Drive folder info with webViewLink
        
    Returns:
        Formatted comment text
    """
    company_display = canon["company_name"] or "[MISSING]"
    payment_display = "Yes" if canon["payment_received"] else "No"
    contract_display = "Yes" if canon["contract_signed"] else "No"
    
    comment = f"""Phase 0 Intake

Client: {canon["client_name"]}
Company: {company_display}
Email(s): {canon["email"]}
Payment Received: {payment_display}
Contract Signed: {contract_display}

Artifacts
Invoice Receipt: {canon["invoice_file_url"] or "N/A"}
Signed Contract: {canon["contract_file_url"] or "N/A"}
Client Drive Root: {drive_folder["webViewLink"]}
"""
    
    return comment

