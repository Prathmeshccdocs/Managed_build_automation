"""
Phase 3 - Main orchestration for CS Manager meeting scheduling.

This module handles client onboarding form submissions to:
1. Read CS Manager weekly availability patterns from the sheet
2. Match client's preferred time slots with CSM availability
3. Check actual calendar availability using Free/Busy API
4. Schedule a recurring Google Calendar meeting (60 minutes weekly, no end date)
5. Add client as guest attendee with Google Meet link
"""
import logging
from typing import Dict, Optional, List
from datetime import timedelta

from Phase_1.settings import Settings
from Phase_3 import availability
from Phase_3 import calendar_scheduler

logger = logging.getLogger(__name__)


def process_phase_3(
    client_name: str,
    company_name: str,
    client_email: str,
    client_time_slots: List[Dict[str, str]],
    service_account_file: str,
    settings: Settings,
    dry_run: bool = False
) -> Optional[Dict[str, any]]:
    """
    Execute Phase 3: Schedule recurring CS Manager meeting based on client preferences.
    
    NEW: Accepts client's 2 preferred time slots and matches with CSM availability.
    
    Args:
        client_name: Client name
        company_name: Company name
        client_email: Client email address
        client_time_slots: List of 2 preferred time slots from client
                          Each slot: {'day': 'Monday', 'time_range': '9:00 AM - 10:00 AM'}
        service_account_file: Path to service account JSON file
        settings: Application settings
        dry_run: If True, skip actual creation
        
    Returns:
        Dictionary with meeting details if successful, None if failed
    """
    logger.info("=" * 60)
    logger.info("PHASE 3: CS MANAGER RECURRING MEETING SCHEDULING")
    logger.info("=" * 60)
    logger.info(f"Client: {client_name}")
    logger.info(f"Company: {company_name}")
    logger.info(f"Email: {client_email}")
    
    print("\n" + "=" * 80, flush=True)
    print("PHASE 3: CS MANAGER RECURRING MEETING SCHEDULING", flush=True)
    print("=" * 80, flush=True)
    print(f"Client: {client_name}", flush=True)
    print(f"Company: {company_name}", flush=True)
    print(f"Email: {client_email}", flush=True)
    
    results = {}
    
    try:
        # Validate client time slots
        if not client_time_slots or len(client_time_slots) < 2:
            print("ERROR: Client must provide 2 preferred time slots", flush=True)
            logger.error("Client must provide 2 preferred time slots")
            return None
        
        # Step 1: Read CS Manager availability patterns
        print("\nStep 1/4: Reading CS Manager weekly availability patterns...", flush=True)
        logger.info("Step 1/4: Reading CS Manager weekly availability patterns")
        
        csm_patterns = availability.read_availability_sheet(
            service_account_file=service_account_file,
            settings=settings
        )
        
        if csm_patterns is None:
            print("ERROR: Failed to read availability sheet", flush=True)
            logger.error("Failed to read availability sheet")
            return None
        
        if not csm_patterns:
            print("WARNING: No CSM availability patterns found", flush=True)
            logger.warning("No CSM availability patterns found")
            print("NOTE: CS Team needs to fill in weekly availability patterns before meetings can be scheduled", flush=True)
            return None
        
        print(f"SUCCESS: Found {len(csm_patterns)} CSM availability patterns", flush=True)
        logger.info(f"Found {len(csm_patterns)} CSM availability patterns")
        
        # Step 2: Match client slots with CSM availability
        print("\nStep 2/4: Matching client preferences with CSM availability...", flush=True)
        logger.info("Step 2/4: Matching client preferences with CSM availability")
        
        matched_slot = availability.match_client_to_csm(
            client_time_slots=client_time_slots,
            csm_patterns=csm_patterns,
            service_account_file=service_account_file
        )
        
        if not matched_slot:
            print("ERROR: Could not find matching CSM availability", flush=True)
            logger.error("Could not find matching CSM availability")
            return None
        
        results['matched_slot'] = matched_slot
        print(f"\nSUCCESS: Matched with {matched_slot['cs_manager']}", flush=True)
        logger.info(f"Matched with {matched_slot['cs_manager']}")
        
        # Step 3: Schedule recurring Google Calendar meeting
        print("\nStep 3/4: Scheduling recurring Google Calendar meeting...", flush=True)
        logger.info("Step 3/4: Scheduling recurring Google Calendar meeting")
        
        # Get slot details
        cs_manager_email = matched_slot.get('cs_manager_email', '')
        cs_manager_calendar_id = matched_slot.get('cs_manager_calendar_id', '')
        meeting_start = matched_slot['start_datetime']
        meeting_end = matched_slot['end_datetime']
        
        # Calculate duration from matched slot
        duration_minutes = int((meeting_end - meeting_start).total_seconds() / 60)
        
        meeting_result = calendar_scheduler.create_meeting(
            service_account_file=service_account_file,
            client_name=client_name,
            company_name=company_name,
            client_email=client_email,
            cs_manager_name=matched_slot['cs_manager'],
            cs_manager_email=cs_manager_email,
            cs_manager_calendar_id=cs_manager_calendar_id,
            start_datetime=meeting_start,
            end_datetime=meeting_end,
            meeting_duration_minutes=duration_minutes,
            recurring=True,  # Recurring weekly meeting
            dry_run=dry_run
        )
        
        if meeting_result:
            results['meeting'] = meeting_result
            print(f"\nSUCCESS: Recurring meeting scheduled!", flush=True)
            logger.info("Recurring meeting scheduled successfully")
        else:
            print("ERROR: Failed to schedule meeting", flush=True)
            logger.error("Failed to schedule meeting")
            return None
        
        # Step 4: Update CSM assignment count
        print("\nStep 4/4: Updating CSM assignment count...", flush=True)
        logger.info("Step 4/4: Updating CSM assignment count")
        
        availability.update_csm_assignment_count(cs_manager_email, increment=1)
        print(f"SUCCESS: Updated assignment count for {matched_slot['cs_manager']}", flush=True)
        logger.info(f"Updated assignment count for {matched_slot['cs_manager']}")
        
        # Summary
        print("\n" + "=" * 80, flush=True)
        print("PHASE 3 COMPLETED SUCCESSFULLY", flush=True)
        print(f"  CS Manager: {matched_slot['cs_manager']}", flush=True)
        print(f"  Day: {matched_slot['matched_day']}", flush=True)
        print(f"  Time: {matched_slot.get('matched_time_range', matched_slot.get('csm_available_time', matched_slot['available_time']))}", flush=True)
        print(f"  First Meeting: {meeting_start.strftime('%B %d, %Y at %I:%M %p %Z')}", flush=True)
        print(f"  Recurring: Every {meeting_start.strftime('%A')} (no end date)", flush=True)
        if 'meeting' in results:
            meeting_info = results['meeting']
            if meeting_info.get('event_link'):
                print(f"  Calendar Link: {meeting_info['event_link']}", flush=True)
        print(f"  Client Email: {client_email}", flush=True)
        print(f"\n  [NOTE] CSM will manually send meeting invite to client", flush=True)
        print("=" * 80, flush=True)
        
        logger.info("=" * 60)
        logger.info("PHASE 3 COMPLETED SUCCESSFULLY")
        logger.info("=" * 60)
        
        return results
        
    except Exception as e:
        print(f"\nERROR in Phase 3: {e}", flush=True)
        logger.error(f"Error in Phase 3: {e}", exc_info=True)
        
        print("=" * 80, flush=True)
        print("PHASE 3 FAILED WITH EXCEPTION", flush=True)
        print("=" * 80, flush=True)
        logger.error("=" * 60)
        logger.error("PHASE 3 FAILED WITH EXCEPTION")
        logger.error("=" * 60)
        
        return None


def test_availability_sheet(service_account_file: str):
    """
    Test function to read and display weekly availability patterns.
    
    Args:
        service_account_file: Path to service account JSON file
    """
    print("\n" + "=" * 80)
    print("TESTING CS WEEKLY AVAILABILITY PATTERNS")
    print("=" * 80)
    
    patterns = availability.read_availability_sheet(service_account_file)
    
    if patterns is None:
        print("\nERROR: Could not access availability sheet")
        print("Check:")
        print("  1. Service account has access to the sheet")
        print("  2. Sheet ID is correct")
        print("  3. Tab name 'Internal CS Availability' exists")
        return False
    
    if not patterns:
        print("\nWARNING: Availability sheet is empty or has no valid entries")
        print("CS Team needs to fill in weekly availability patterns")
        return True
    
    print(f"\nFound {len(patterns)} weekly availability patterns:")
    print("-" * 80)
    
    for i, pattern in enumerate(patterns, 1):
        email = pattern.get('cs_manager_email', 'N/A')
        day = pattern.get('day_of_week', 'N/A')
        time = pattern.get('available_time', 'N/A')
        print(f"{i}. {pattern['cs_manager']:20} | {email:30} | {day:10} | {time}")
    
    print("-" * 80)
    
    print("\n" + "=" * 80)
    print("TEST COMPLETED SUCCESSFULLY")
    print("=" * 80)
    print("\nNote: Use full Phase 3 test to check actual calendar availability")
    
    return True

