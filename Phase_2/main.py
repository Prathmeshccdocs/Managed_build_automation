"""
Phase 2 - Main orchestration for Data Warehouse sheet duplication, ClickUp task creation, and Slack integration.

This module is called after Phase 1 completes successfully to:
1. Create a copy of the Data Warehouse template for the new client
2. Create a ClickUp task in the Client List
3. Create Slack channel, add members, send welcome message (Slack only - no email, optional SMS)

Note: Welcome email has been disabled. Phase CRM handles onboarding email separately.
"""
import logging
import os
from typing import Dict, Optional

from Phase_1.settings import Settings
from Phase_2 import sheets
from Phase_2 import clickup_task
from Phase_2 import slack
from Phase_2 import slack_alternatives
from Phase_2 import slack_workflow_webhook
from Phase_2 import email
from Phase_2 import sms

logger = logging.getLogger(__name__)


def load_welcome_message_template(template_file: str = "Phase_2/welcome_message_template.txt") -> str:
    """
    Load welcome message template from file.
    
    Args:
        template_file: Path to template file
        
    Returns:
        Template string
    """
    try:
        if os.path.exists(template_file):
            with open(template_file, 'r', encoding='utf-8') as f:
                return f.read()
        else:
            logger.warning(f"Welcome message template not found: {template_file}")
            return "Welcome to CCDocs, {client_name}!\n\nWe're excited to have {company_name} on board."
    except Exception as e:
        logger.error(f"Error loading welcome message template: {e}")
        return "Welcome to CCDocs, {client_name}!\n\nWe're excited to have {company_name} on board."


def process_phase_2(
    client_name: str,
    company_name: str,
    client_email: str,
    drive_folder_id: str,
    drive_folder_link: str,
    clickup_list_id: str,
    clickup_list_link: str,
    service_account_file: str,
    settings: Settings,
    dry_run: bool = False
) -> Optional[Dict[str, str]]:
    """
    Execute Phase 2: Duplicate sheets, create ClickUp task, and Slack integration.
    
    Args:
        client_name: Client name for the sheet title
        company_name: Company name for the ClickUp task
        client_email: Client email address
        drive_folder_id: Google Drive folder ID from Phase 1
        drive_folder_link: Google Drive folder URL
        clickup_list_id: ClickUp list ID from Phase 1
        clickup_list_link: ClickUp list URL
        service_account_file: Path to service account JSON file
        settings: Application settings
        dry_run: If True, skip actual creation
        
    Returns:
        Dictionary with all results if successful, None if failed
    """
    logger.info("=" * 60)
    logger.info("PHASE 2: SHEETS, CLICKUP TASK & SLACK INTEGRATION")
    logger.info("=" * 60)
    logger.info(f"Client: {client_name}")
    logger.info(f"Company: {company_name}")
    logger.info(f"Email: {client_email}")
    logger.info(f"Drive Folder: {drive_folder_id}")
    
    print("\n" + "=" * 80, flush=True)
    print("PHASE 2: SHEETS, CLICKUP TASK & SLACK INTEGRATION", flush=True)
    print("=" * 80, flush=True)
    print(f"Client: {client_name}", flush=True)
    print(f"Company: {company_name}", flush=True)
    print(f"Email: {client_email}", flush=True)
    print(f"Drive Folder: {drive_folder_id}", flush=True)
    
    results = {}
    
    try:
        # Step 1: Duplicate the sheets - DISABLED
        print("\nStep 1/4: Duplicating Data Warehouse template...", flush=True)
        logger.info("Step 1/4: Data Warehouse template - DISABLED")
        print("SKIPPED: Sheet duplication disabled (manual creation required)", flush=True)
        logger.info("Sheet duplication disabled - skipping Data Warehouse and Appointment Tracker")
        
        # ORIGINAL CODE - COMMENTED OUT FOR REFERENCE
        # sheet_info = sheets.duplicate_data_warehouse_sheet(
        #     client_name=client_name,
        #     drive_folder_id=drive_folder_id,
        #     service_account_file=service_account_file,
        #     settings=settings,
        #     dry_run=dry_run
        # )
        # 
        # if sheet_info:
        #     results['sheets'] = sheet_info
        #     print(f"SUCCESS: Data Warehouse sheets created!", flush=True)
        #     logger.info("Data Warehouse sheets created successfully")
        # else:
        #     print("ERROR: Failed to create Data Warehouse sheets", flush=True)
        #     logger.error("Failed to create Data Warehouse sheets")
        
        # Get sheet links for welcome message (always empty since disabled)
        data_warehouse_link = ""
        appointment_tracker_link = ""
        
        # Step 2: Create ClickUp task in Client List
        print("\nStep 2/4: Creating ClickUp task in Client List...", flush=True)
        logger.info("Step 2/4: Creating ClickUp task in Client List")
        
        clickup_task_result = clickup_task.create_client_task(
            company_name=company_name,
            settings=settings,
            dry_run=dry_run
        )
        
        if clickup_task_result:
            results['clickup_task'] = clickup_task_result
            print(f"SUCCESS: ClickUp task created!", flush=True)
            logger.info("ClickUp task created successfully")
        else:
            print("ERROR: Failed to create ClickUp task", flush=True)
            logger.error("Failed to create ClickUp task")
        
        # Step 3: Slack Integration (channel, members, welcome message)
        print("\nStep 3/4: Slack Integration...", flush=True)
        logger.info("Step 3/4: Slack Integration")
        
        slack_bot_token = getattr(settings, 'slack_bot_token', '')
        slack_user_token = getattr(settings, 'slack_user_token', '')
        slack_method = getattr(settings, 'slack_method', 'create_channel')
        slack_workflow_webhook_url = getattr(settings, 'slack_workflow_webhook_url', '')
        
        if slack_bot_token or slack_user_token or getattr(settings, 'slack_webhook_url', '') or slack_workflow_webhook_url:
            welcome_template = load_welcome_message_template()
            
            # Use appropriate method based on configuration
            # NOTE: Links are passed as empty strings - welcome message is simple text only
            if slack_method == "workflow_webhook" and slack_workflow_webhook_url:
                # Use workflow webhook method (NEW - bypasses bot restrictions)
                print(f"Using Slack Workflow Webhook method", flush=True)
                logger.info("Using Slack Workflow Webhook method")
                
                slack_result = slack_workflow_webhook.process_slack_workflow_integration(
                    company_name=company_name,
                    client_name=client_name,
                    client_email=client_email,
                    workflow_webhook_url=slack_workflow_webhook_url,
                    drive_folder_link="",  # No links in welcome message
                    clickup_list_link="",
                    data_warehouse_link="",
                    appointment_tracker_link="",
                    dry_run=dry_run
                )
                
            elif slack_method == "create_channel":
                # Try to create channel using bot (original method)
                slack_result = slack.process_slack_integration(
                    client_name=client_name,
                    company_name=company_name,
                    client_email=client_email,
                    bot_token=slack_bot_token,
                    welcome_message_template=welcome_template,
                    drive_folder_link="",  # No links in welcome message
                    clickup_list_link="",
                    data_warehouse_link="",
                    appointment_tracker_link="",
                    user_token=slack_user_token,
                    dry_run=dry_run
                )
                
                # If channel creation failed, try workflow webhook as fallback
                if slack_result and not slack_result.get('channel_created'):
                    logger.info("Bot channel creation failed, trying workflow webhook...")
                    print("Bot channel creation failed, trying workflow webhook...", flush=True)
                    
                    if slack_workflow_webhook_url:
                        logger.info("Workflow webhook URL configured, attempting fallback...")
                        print("Workflow webhook configured, attempting fallback...", flush=True)
                        
                        slack_result = slack_workflow_webhook.process_slack_workflow_integration(
                            company_name=company_name,
                            client_name=client_name,
                            client_email=client_email,
                            workflow_webhook_url=slack_workflow_webhook_url,
                            drive_folder_link="",  # No links in welcome message
                            clickup_list_link="",
                            data_warehouse_link="",
                            appointment_tracker_link="",
                            dry_run=dry_run
                        )
                    else:
                        logger.info("No workflow webhook URL, trying other alternatives...")
                        slack_method = "default_channel"  # Fallback to default channel
                        slack_result = None
            else:
                # Other alternative methods (default_channel, dm, webhook)
                slack_result = None
            
            # Use alternative methods if still no success
            if slack_method not in ["create_channel", "workflow_webhook"] or (slack_result and not slack_result.get('channel_created')):
                print(f"Using Slack alternative method: {slack_method}", flush=True)
                logger.info(f"Using Slack alternative method: {slack_method}")
                
                slack_result = slack_alternatives.process_slack_alternative(
                    client_name=client_name,
                    company_name=company_name,
                    client_email=client_email,
                    bot_token=slack_bot_token,
                    welcome_message_template=welcome_template,
                    drive_folder_link="",  # No links in welcome message
                    clickup_list_link="",
                    data_warehouse_link="",
                    appointment_tracker_link="",
                    method=slack_method,
                    default_channel_id=getattr(settings, 'slack_default_channel_id', ''),
                    webhook_url=getattr(settings, 'slack_webhook_url', ''),
                    dry_run=dry_run
                )
            
            if slack_result:
                results['slack'] = slack_result
                if slack_result.get('channel_created') or slack_result.get('message_sent'):
                    print(f"SUCCESS: Slack integration completed!", flush=True)
                    logger.info("Slack integration completed successfully")
                else:
                    print(f"WARNING: Slack integration partially completed", flush=True)
                    logger.warning("Slack integration partially completed")
            else:
                print("WARNING: Slack integration failed", flush=True)
                print("NOTE: Automation will continue with other steps", flush=True)
                logger.warning("Slack integration failed - continuing with other steps")
        else:
            print("SKIPPED: Slack bot token/webhook not configured", flush=True)
            logger.warning("Slack not configured, skipping Slack integration")
        
        # Step 4: Send Welcome Email - DISABLED
        # Welcome email has been disabled as per configuration
        # Phase CRM onboarding email still works separately
        print("\nStep 4/4: Sending Welcome Email...", flush=True)
        logger.info("Step 4/4: Welcome Email - SKIPPED (disabled)")
        print("SKIPPED: Welcome email disabled", flush=True)
        results['email'] = {'sent': False, 'skipped': True}
        
        # ORIGINAL EMAIL CODE - COMMENTED OUT FOR REFERENCE
        # sender_email = getattr(settings, 'email_sender_address', '')
        # if sender_email and client_email:
        #     welcome_template = load_welcome_message_template()
        #     welcome_message = slack.format_welcome_message(
        #         template=welcome_template,
        #         client_name=client_name,
        #         company_name=company_name,
        #         drive_folder_link=drive_folder_link,
        #         clickup_list_link=clickup_list_link,
        #         data_warehouse_link=data_warehouse_link,
        #         appointment_tracker_link=appointment_tracker_link
        #     )
        #     
        #     email_subject = f"Welcome to CCDocs, {company_name}!"
        #     
        #     # Use OAuth token file (same as Phase CRM)
        #     token_file = "token.json"
        #     
        #     email_sent = email.send_email(
        #         token_file=token_file,
        #         sender_email=sender_email,
        #         recipient_email=client_email,
        #         subject=email_subject,
        #         body_text=welcome_message,
        #         dry_run=dry_run
        #     )
        #     
        #     if email_sent:
        #         results['email'] = {'sent': True}
        #         print(f"SUCCESS: Welcome email sent!", flush=True)
        #         logger.info("Welcome email sent successfully")
        #     else:
        #         results['email'] = {'sent': False}
        #         print("ERROR: Failed to send welcome email", flush=True)
        #         logger.error("Failed to send welcome email")
        # else:
        #     print("SKIPPED: Email sender not configured or client email missing", flush=True)
        #     logger.warning("Email sender not configured, skipping email")
        
        # Optional: Send SMS (if enabled and phone number available)
        if getattr(settings, 'enable_sms', False):
            client_phone = getattr(settings, 'client_phone', '')
            if client_phone:
                welcome_template = load_welcome_message_template()
                # SMS uses simple welcome message without links (same as Slack)
                welcome_message = slack.format_welcome_message(
                    template=welcome_template,
                    client_name=client_name,
                    company_name=company_name,
                    drive_folder_link="",
                    clickup_list_link="",
                    data_warehouse_link="",
                    appointment_tracker_link=""
                )
                
                sms_sent = sms.send_sms(
                    phone_number=client_phone,
                    message=welcome_message,
                    dry_run=dry_run
                )
                
                if sms_sent:
                    results['sms'] = {'sent': True}
                else:
                    results['sms'] = {'sent': False}
        
        # Summary
        print("\n" + "=" * 80, flush=True)
        print("PHASE 2 COMPLETED", flush=True)
        print("  - Sheets: SKIPPED (disabled)", flush=True)
        if 'clickup_task' in results:
            print("  - ClickUp Task: SUCCESS", flush=True)
        else:
            print("  - ClickUp Task: FAILED", flush=True)
        if 'slack' in results:
            slack_res = results['slack']
            if slack_res.get('channel_created') and (slack_res.get('members_added') or slack_res.get('message_sent')):
                print("  - Slack: SUCCESS", flush=True)
            else:
                print("  - Slack: PARTIALLY COMPLETED", flush=True)
        else:
            print("  - Slack: SKIPPED", flush=True)
        if 'email' in results:
            if results['email'].get('sent'):
                print("  - Email: SUCCESS", flush=True)
            else:
                print("  - Email: FAILED", flush=True)
        else:
            print("  - Email: SKIPPED", flush=True)
        print("=" * 80, flush=True)
        logger.info("=" * 60)
        logger.info("PHASE 2 COMPLETED")
        logger.info("=" * 60)
        
        # Phase 2 is successful if clickup_task succeeded (sheets disabled)
        if 'clickup_task' in results:
            return results
        else:
            logger.error("Phase 2 failed - ClickUp task creation failed")
            return None
            
    except Exception as e:
        print(f"\nERROR in Phase 2: {e}", flush=True)
        logger.error(f"Error in Phase 2: {e}", exc_info=True)
        
        print("=" * 80, flush=True)
        print("PHASE 2 FAILED WITH EXCEPTION", flush=True)
        print("=" * 80, flush=True)
        logger.error("=" * 60)
        logger.error("PHASE 2 FAILED WITH EXCEPTION")
        logger.error("=" * 60)
        
        return None

