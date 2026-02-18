"""
Phase CRM - Main orchestration for client onboarding email automation.

This module is called after Phase 2 completes successfully to:
1. Send onboarding email to client with form link and calendar sync instructions
"""
import logging
import os
from typing import Dict, Optional

from phase_crm import email

logger = logging.getLogger(__name__)


def process_phase_crm(
    client_name: str,
    company_name: str,
    client_email: str,
    token_file: str = "token.json",
    sender_email: str = "notification@ccdocs.com",
    dry_run: bool = False,
    settings: any = None
) -> Optional[Dict[str, str]]:
    """
    Execute Phase CRM: Send onboarding email to client.
    
    Args:
        client_name: Client name
        company_name: Company name
        client_email: Client email address
        token_file: Path to token.json file (OAuth credentials)
        sender_email: Email address to send from
        dry_run: If True, skip actual sending
        settings: Application settings object
        
    Returns:
        Dictionary with results if successful, None if failed
    """
    logger.info("=" * 60)
    logger.info("PHASE CRM: CLIENT ONBOARDING EMAIL")
    logger.info("=" * 60)
    logger.info(f"Client: {client_name}")
    logger.info(f"Company: {company_name}")
    logger.info(f"Email: {client_email}")
    logger.info(f"Sender: {sender_email}")
    
    print("\n" + "=" * 80, flush=True)
    print("PHASE CRM: CLIENT ONBOARDING EMAIL", flush=True)
    print("=" * 80, flush=True)
    print(f"Client: {client_name}", flush=True)
    print(f"Company: {company_name}", flush=True)
    print(f"Email: {client_email}", flush=True)
    print(f"Sender: {sender_email}", flush=True)
    
    results = {}
    
    try:
        # Validate token file exists
        if not os.path.exists(token_file):
            error_msg = f"Token file not found: {token_file}"
            logger.error(error_msg)
            print(f"ERROR: {error_msg}", flush=True)
            return None
        
        # Validate client email
        if not client_email or not client_email.strip():
            error_msg = "Client email is required"
            logger.error(error_msg)
            print(f"ERROR: {error_msg}", flush=True)
            return None
        
        # Send onboarding email
        print("\nSending onboarding email...", flush=True)
        logger.info("Sending onboarding email")
        
        email_sent = email.send_onboarding_email(
            token_file=token_file,
            sender_email=sender_email,
            recipient_email=client_email.strip(),
            client_name=client_name,
            company_name=company_name,
            dry_run=dry_run,
            settings=settings
        )
        
        if email_sent:
            results['email'] = {'sent': True}
            print(f"SUCCESS: Onboarding email sent!", flush=True)
            logger.info("Onboarding email sent successfully")
        else:
            results['email'] = {'sent': False}
            error_msg = "Failed to send onboarding email"
            print(f"ERROR: {error_msg}", flush=True)
            logger.error(error_msg)
            return None  # Stop automation if email fails
        
        # Summary
        print("\n" + "=" * 80, flush=True)
        print("PHASE CRM COMPLETED", flush=True)
        if 'email' in results:
            if results['email'].get('sent'):
                print("  - Onboarding Email: SUCCESS", flush=True)
            else:
                print("  - Onboarding Email: FAILED", flush=True)
        print("=" * 80, flush=True)
        logger.info("=" * 60)
        logger.info("PHASE CRM COMPLETED")
        logger.info("=" * 60)
        
        return results
            
    except Exception as e:
        print(f"\nERROR in Phase CRM: {e}", flush=True)
        logger.error(f"Error in Phase CRM: {e}", exc_info=True)
        
        print("=" * 80, flush=True)
        print("PHASE CRM FAILED WITH EXCEPTION", flush=True)
        print("=" * 80, flush=True)
        logger.error("=" * 60)
        logger.error("PHASE CRM FAILED WITH EXCEPTION")
        logger.error("=" * 60)
        
        return None

