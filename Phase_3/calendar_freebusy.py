"""
Google Calendar Free/Busy API operations.
Check if CS Manager calendars have available time slots.
"""
import logging
from typing import Optional, List, Dict
from datetime import datetime, timedelta
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Import rate limiters from Phase_1
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from Phase_1.rate_limiter import with_retry

logger = logging.getLogger(__name__)

# Google Calendar API scopes
SCOPES = [
    'https://www.googleapis.com/auth/calendar',
    'https://www.googleapis.com/auth/calendar.events',
    'https://www.googleapis.com/auth/calendar.freebusy'
]


def get_calendar_service(service_account_file: str):
    """
    Create and return Google Calendar API service.
    
    Args:
        service_account_file: Path to service account JSON file
        
    Returns:
        Google Calendar API service instance
    """
    logger.debug(f"Loading service account from: {service_account_file}")
    
    credentials = service_account.Credentials.from_service_account_file(
        service_account_file,
        scopes=SCOPES
    )
    
    service = build('calendar', 'v3', credentials=credentials)
    logger.debug("Google Calendar API service initialized")
    
    return service


@with_retry(max_retries=3, retry_delay=2.0)
def check_calendar_free(
    service_account_file: str,
    calendar_id: str,
    start_datetime: datetime,
    end_datetime: datetime
) -> bool:
    """
    Check if a calendar is free during a specific time slot.
    
    Args:
        service_account_file: Path to service account JSON file
        calendar_id: Calendar ID to check
        start_datetime: Slot start time
        end_datetime: Slot end time
        
    Returns:
        True if calendar is free, False if busy or error
    """
    logger.info(f"Checking calendar: {calendar_id}")
    logger.info(f"  Time: {start_datetime.strftime('%A %I:%M %p')} - {end_datetime.strftime('%I:%M %p %Z')}")
    
    try:
        calendar_service = get_calendar_service(service_account_file)
        
        # Query free/busy information
        body = {
            "timeMin": start_datetime.isoformat(),
            "timeMax": end_datetime.isoformat(),
            "items": [{"id": calendar_id}]
        }
        
        freebusy_result = calendar_service.freebusy().query(body=body).execute()
        
        # Check if there are any busy periods
        calendars = freebusy_result.get('calendars', {})
        calendar_info = calendars.get(calendar_id, {})
        
        # Check for errors (calendar not found or no access)
        if 'errors' in calendar_info:
            errors = calendar_info.get('errors', [])
            for error in errors:
                error_reason = error.get('reason', 'unknown')
                logger.error(f"Calendar API error for {calendar_id}: {error_reason}")
                if error_reason == 'notFound':
                    print(f"\n[ERROR] Calendar not accessible: {calendar_id}", flush=True)
                    print(f"   CSM needs to share their calendar with:", flush=True)
                    print(f"   managed-cc-build@managed-cc-build.iam.gserviceaccount.com", flush=True)
                    print(f"   Permission: 'Make changes to events'", flush=True)
            return False
        
        busy_periods = calendar_info.get('busy', [])
        
        if busy_periods:
            logger.info(f"Calendar {calendar_id} is BUSY")
            logger.info(f"  Conflicts: {len(busy_periods)}")
            for period in busy_periods:
                logger.debug(f"    Busy: {period.get('start')} - {period.get('end')}")
            return False
        
        logger.info(f"Calendar {calendar_id} is FREE ✓")
        return True
        
    except HttpError as e:
        error_str = str(e)
        logger.error(f"HTTP error checking calendar: {e}")
        
        if 'notFound' in error_str or 'forbidden' in error_str.lower():
            print(f"\n[ERROR] Cannot access calendar: {calendar_id}", flush=True)
            print(f"   CSM needs to share their calendar with:", flush=True)
            print(f"   managed-cc-build@managed-cc-build.iam.gserviceaccount.com", flush=True)
            print(f"   Permission: 'Make changes to events'", flush=True)
        
        return False
        
    except Exception as e:
        logger.error(f"Error checking calendar availability: {e}", exc_info=True)
        print(f"\n[ERROR] Error checking calendar {calendar_id}: {e}", flush=True)
        return False


def find_earliest_free_slot(
    service_account_file: str,
    availability_patterns: List[Dict],
    meeting_duration_minutes: int = 30
) -> Optional[Dict]:
    """
    Find the earliest free time slot across all CS Manager availability patterns.
    
    This function:
    1. Takes weekly availability patterns (e.g., "Monday 12-3 PM")
    2. For each pattern, calculates the next occurrence
    3. Breaks the time range into possible meeting slots
    4. Checks each CS Manager's actual calendar for conflicts
    5. Returns the earliest truly available slot
    
    Args:
        service_account_file: Path to service account JSON file
        availability_patterns: List of weekly availability patterns
        meeting_duration_minutes: Meeting duration in minutes (default 30)
        
    Returns:
        Dictionary with slot details or None if no slots available
    """
    from Phase_3.availability import parse_time, get_next_weekday, get_time_slots_in_range, EST
    
    logger.info("Finding earliest free calendar slot...")
    print("\nChecking CS Manager calendars for availability...", flush=True)
    
    if not availability_patterns:
        logger.warning("No availability patterns provided")
        return None
    
    # Generate candidate slots from patterns
    candidate_slots = []
    
    for pattern in availability_patterns:
        cs_manager = pattern['cs_manager']
        cs_manager_email = pattern['cs_manager_email']
        cs_manager_calendar_id = pattern['cs_manager_calendar_id']
        day_of_week_num = pattern['day_of_week_num']
        day_of_week = pattern['day_of_week']
        time_range = parse_time(pattern['available_time'])
        
        if not time_range:
            logger.warning(f"Could not parse time range for {cs_manager}: {pattern['available_time']}")
            continue
        
        start_time, end_time = time_range
        
        # Get next occurrence of this weekday
        next_occurrence = get_next_weekday(day_of_week_num)
        
        # Get all possible 30-min slots in the time range
        possible_slots = get_time_slots_in_range(start_time, end_time, meeting_duration_minutes)
        
        for slot_start_time in possible_slots:
            slot_start_datetime = EST.localize(
                datetime.combine(next_occurrence.date(), slot_start_time)
            )
            slot_end_datetime = slot_start_datetime + timedelta(minutes=meeting_duration_minutes)
            
            candidate_slots.append({
                **pattern,
                'slot_start_datetime': slot_start_datetime,
                'slot_end_datetime': slot_end_datetime,
                'slot_start_time': slot_start_time.strftime('%I:%M %p'),
                'slot_date': slot_start_datetime.strftime('%Y-%m-%d'),
                'slot_day': day_of_week
            })
    
    # Sort by datetime (earliest first)
    candidate_slots.sort(key=lambda x: x['slot_start_datetime'])
    
    logger.info(f"Generated {len(candidate_slots)} candidate slots from {len(availability_patterns)} patterns")
    print(f"Found {len(candidate_slots)} potential time slots", flush=True)
    
    # Check each slot until we find one that's free
    checked_count = 0
    for slot in candidate_slots:
        checked_count += 1
        cs_manager = slot['cs_manager']
        cs_manager_calendar_id = slot['cs_manager_calendar_id']
        start_dt = slot['slot_start_datetime']
        end_dt = slot['slot_end_datetime']
        
        logger.debug(f"Checking slot {checked_count}/{len(candidate_slots)}: {cs_manager} on {start_dt}")
        print(f"  Checking: {cs_manager} - {slot['slot_day']} {slot['slot_start_time']}...", flush=True, end='')
        
        # Check if calendar is free
        is_free = check_calendar_free(service_account_file, cs_manager_calendar_id, start_dt, end_dt)
        
        if is_free:
            print(" ✓ AVAILABLE", flush=True)
            logger.info(f"Found free slot: {cs_manager} at {start_dt}")
            print(f"\n✓ Found available slot:", flush=True)
            print(f"  CS Manager: {cs_manager}", flush=True)
            print(f"  Day: {slot['slot_day']}", flush=True)
            print(f"  Time: {slot['slot_start_time']}", flush=True)
            print(f"  Date: {slot['slot_date']}", flush=True)
            return slot
        else:
            print(" ✗ Busy", flush=True)
            logger.debug(f"Slot busy: {cs_manager} at {start_dt}")
    
    # No free slots found
    logger.warning(f"No free slots found after checking {checked_count} candidates")
    print(f"\n✗ No available slots found (checked {checked_count} candidates)", flush=True)
    return None

