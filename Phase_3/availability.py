"""
Google Sheets operations for reading and updating CS Manager availability.
"""
import logging
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import pytz

# Import rate limiters from Phase_1
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from Phase_1.rate_limiter import with_retry, _sheets_limiter

logger = logging.getLogger(__name__)

# Google Sheets API scopes
SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive.readonly'
]

# Eastern Standard Time
EST = pytz.timezone('US/Eastern')

# Day of week mapping
DAY_OF_WEEK_MAP = {
    'monday': 0,
    'tuesday': 1,
    'wednesday': 2,
    'thursday': 3,
    'friday': 4,
    'saturday': 5,
    'sunday': 6,
    'mon': 0,
    'tue': 1,
    'wed': 2,
    'thu': 3,
    'fri': 4,
    'sat': 5,
    'sun': 6
}


def test_availability_sheet(service_account_file: str, settings: any = None):
    """
    Test function to read and display weekly availability patterns.
    
    Args:
        service_account_file: Path to service account JSON file
        settings: Application settings
    """
    print("\n" + "=" * 80)
    print("TESTING CS WEEKLY AVAILABILITY PATTERNS")
    print("=" * 80)
    
    patterns = availability.read_availability_sheet(service_account_file, settings)}")
    
    credentials = service_account.Credentials.from_service_account_file(
        service_account_file,
        scopes=SCOPES
    )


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


@with_retry(max_retries=3, retry_delay=2.0)
def read_availability_sheet(
    service_account_file: str,
    settings: any = None
) -> Optional[List[Dict[str, str]]]:
    """
    Read CS Manager weekly availability patterns from the sheet.
    
    NEW FORMAT: Reads weekly patterns (day + time) instead of specific dates.
    
    Returns list of weekly availability patterns:
    [
        {
            'row_index': 2,
            'cs_manager': 'John Doe',
            'cs_manager_email': 'john@example.com',
            'cs_manager_calendar_id': 'john@example.com',
            'day_of_week': 'Monday',
            'day_of_week_num': 0,
            'available_time': '9:00 AM - 10:00 AM',
            'start_time': time(9, 0),
            'end_time': time(10, 0)
        },
        ...
    ]
    
    Args:
        service_account_file: Path to service account JSON file
        
    Returns:
        List of weekly availability patterns or None on failure
    """
    from Phase_3.cs_manager_lookup import get_cs_manager_lookup
    
    # Use settings if provided, otherwise fallback to potentially hardcoded values (which we removed)
    sheet_id = settings.cs_availability_sheet_id if settings else ""
    tab_name = settings.cs_availability_tab_name if settings else "Internal CS Availability"

    logger.info("Reading CS Manager weekly availability patterns...")
    logger.info(f"Sheet ID: {sheet_id}")
    logger.info(f"Tab: {tab_name}")
    
    print("\nReading CS Manager weekly availability patterns...", flush=True)
    
    # Load CS Manager lookup
    cs_lookup = get_cs_manager_lookup()
    
    try:
        sheets_service = get_sheets_service(service_account_file)
        
        # Read the sheet data (assume headers in row 1, data starts row 2)
        # Reading only columns A-C (CS Manager, Available day, Available Times)
        _sheets_limiter.wait()
    result = sheets_service.spreadsheets().values().get(
        spreadsheetId=sheet_id,
        range=f"'{tab_name}'!A2:C1000"  # Read up to row 1000
    ).execute()
        
        values = result.get('values', [])
        
        if not values:
            logger.warning("No data found in availability sheet")
            print("WARNING: No availability data found", flush=True)
            return []
        
        logger.info(f"Found {len(values)} rows of data")
        print(f"Found {len(values)} availability entries", flush=True)
        
        # Parse rows
        availability_patterns = []
        for i, row in enumerate(values):
            # Row index is i+2 (because data starts at row 2)
            row_index = i + 2
            
            # Skip empty rows
            if not row or len(row) < 3:
                continue
            
            cs_manager = row[0].strip() if row[0] else ""
            available_day = row[1].strip() if row[1] else ""
            available_time = row[2].strip() if row[2] else ""
            
            # Skip if any required field is empty
            if not cs_manager or not available_day or not available_time:
                continue
            
            # Look up CS Manager info (email and calendar ID) from config
            manager_info = cs_lookup.find_manager(cs_manager)
            
            if not manager_info:
                logger.warning(f"Row {row_index}: CS Manager '{cs_manager}' not found in config, skipping")
                print(f"WARNING: Row {row_index} - '{cs_manager}' not found in cs_manager_config.json, skipping", flush=True)
                
                # Send admin notification if enabled
                if cs_lookup.is_admin_notification_enabled():
                    admin_email = cs_lookup.get_admin_email()
                    logger.info(f"Sending admin notification about unknown CS Manager: {cs_manager}")
                    _send_admin_notification(
                        admin_email=admin_email,
                        subject=f"Unknown CS Manager in Availability Sheet",
                        message=f"CS Manager '{cs_manager}' in row {row_index} not found in cs_manager_config.json. Please add them to the config or update the sheet."
                    )
                continue
            
            cs_manager_calendar_id = manager_info.get('calendar_id')
            
            if not cs_manager_calendar_id:
                logger.warning(f"Row {row_index}: CS Manager '{cs_manager}' missing calendar ID in config, skipping")
                print(f"WARNING: Row {row_index} - '{cs_manager}' has incomplete config, skipping", flush=True)
                continue
            
            # For personal calendars, calendar_id is the email address
            cs_manager_email = cs_manager_calendar_id
            
            # Parse day of week
            day_of_week = available_day.strip().lower()
            day_of_week_num = DAY_OF_WEEK_MAP.get(day_of_week)
            
            if day_of_week_num is None:
                logger.warning(f"Row {row_index}: Invalid day of week '{available_day}', skipping")
                print(f"WARNING: Row {row_index} invalid day '{available_day}', skipping", flush=True)
                continue
            
            # Parse time range
            time_range = parse_time(available_time)
                
            if not time_range:
                logger.warning(f"Row {row_index}: Could not parse time '{available_time}', skipping")
                print(f"WARNING: Row {row_index} invalid time '{available_time}', skipping", flush=True)
                continue
            
            start_time, end_time = time_range
            
            record = {
                'row_index': row_index,
                'cs_manager': manager_info.get('name'),  # Use canonical name from config
                'cs_manager_email': cs_manager_email,
                'cs_manager_calendar_id': cs_manager_calendar_id,
                'day_of_week': available_day.strip().capitalize(),  # Normalize capitalization
                'day_of_week_num': day_of_week_num,
                'available_time': available_time,
                'start_time': start_time,
                'end_time': end_time
            }
            
            availability_patterns.append(record)
            logger.debug(f"Row {row_index}: {cs_manager} ({cs_manager_email}) | {available_day} | {available_time}")
        
        logger.info(f"Parsed {len(availability_patterns)} weekly availability patterns")
        print(f"Found {len(availability_patterns)} weekly availability patterns", flush=True)
        
        return availability_patterns
        
    except HttpError as e:
        logger.error(f"HTTP error reading availability sheet: {e}")
        logger.error(f"Error details: {e.content.decode('utf-8') if e.content else 'No details'}")
        print(f"ERROR: Could not read availability sheet: {e}", flush=True)
        return None
        
    except Exception as e:
        logger.error(f"Unexpected error reading availability sheet: {e}", exc_info=True)
        print(f"ERROR: Failed to read availability sheet: {e}", flush=True)
        return None


def parse_date(date_str: str) -> Optional[datetime]:
    """
    Parse date string to datetime object.
    
    Supports formats:
    - 11/15/2025
    - 11-15-2025
    - 2025-11-15
    
    Args:
        date_str: Date string
        
    Returns:
        datetime object in EST timezone or None if parsing fails
    """
    date_formats = [
        '%m/%d/%Y',   # 11/15/2025
        '%m-%d-%Y',   # 11-15-2025
        '%Y-%m-%d',   # 2025-11-15
        '%m/%d/%y',   # 11/15/25
        '%m-%d-%y',   # 11-15-25
    ]
    
    for fmt in date_formats:
        try:
            naive_dt = datetime.strptime(date_str.strip(), fmt)
            # Make it timezone-aware (EST)
            aware_dt = EST.localize(naive_dt)
            return aware_dt
        except ValueError:
            continue
    
    logger.warning(f"Could not parse date: {date_str}")
    return None


def get_next_weekday(target_day: int, from_date: datetime = None) -> datetime:
    """
    Get the next occurrence of a specific weekday.
    
    Args:
        target_day: Target day of week (0=Monday, 6=Sunday)
        from_date: Starting date (default: today in EST)
        
    Returns:
        datetime object for the next occurrence of target_day in EST timezone
    """
    if from_date is None:
        from_date = datetime.now(EST)
    
    days_ahead = target_day - from_date.weekday()
    if days_ahead <= 0:  # Target day already happened this week
        days_ahead += 7
    
    next_date = from_date + timedelta(days=days_ahead)
    return next_date


def parse_time(time_str: str) -> Optional[Tuple[datetime, datetime]]:
    """
    Parse time string to start and end time.
    
    Supports formats:
    - "9:00 AM - 10:00 AM"
    - "09:00 - 10:00"
    - "9-10 AM"
    
    Args:
        time_str: Time string
        
    Returns:
        Tuple of (start_time, end_time) as time objects or None if parsing fails
    """
    time_str = time_str.strip()
    
    # Split by dash or hyphen
    parts = None
    if ' - ' in time_str:
        parts = time_str.split(' - ')
    elif '-' in time_str:
        parts = time_str.split('-')
    
    if not parts or len(parts) != 2:
        logger.warning(f"Could not parse time range: {time_str}")
        return None
    
    start_str = parts[0].strip()
    end_str = parts[1].strip()
    
    # Time formats to try
    time_formats = [
        '%I:%M %p',  # 9:00 AM
        '%I %p',     # 9 AM
        '%H:%M',     # 09:00
        '%H',        # 09
    ]
    
    start_time = None
    end_time = None
    
    for fmt in time_formats:
        try:
            start_time = datetime.strptime(start_str, fmt).time()
            break
        except ValueError:
            continue
    
    for fmt in time_formats:
        try:
            end_time = datetime.strptime(end_str, fmt).time()
            break
        except ValueError:
            continue
    
    if start_time and end_time:
        return (start_time, end_time)
    
    logger.warning(f"Could not parse time: {time_str}")
    return None


def get_time_slots_in_range(start_time: datetime.time, end_time: datetime.time, duration_minutes: int = 30) -> List[datetime.time]:
    """
    Get all possible time slots within a time range.
    
    Args:
        start_time: Range start time
        end_time: Range end time
        duration_minutes: Slot duration in minutes
        
    Returns:
        List of possible start times for slots
    """
    slots = []
    current = datetime.combine(datetime.today(), start_time)
    end = datetime.combine(datetime.today(), end_time)
    
    while current + timedelta(minutes=duration_minutes) <= end:
        slots.append(current.time())
        current += timedelta(minutes=duration_minutes)
    
    return slots


def find_earliest_available_slot(
    availability_records: List[Dict[str, str]]
) -> Optional[Dict[str, any]]:
    """
    Find the earliest available time slot.
    
    If multiple managers are available at the same time, pick the first one in the list.
    
    Args:
        availability_records: List of availability records with parsed datetimes
        
    Returns:
        Best availability record with datetime, or None if none available
    """
    logger.info("Finding earliest available slot...")
    
    if not availability_records:
        logger.warning("No availability records to search")
        return None
    
    # Sort by start_datetime (earliest first), then by row_index (first in list)
    availability_records.sort(key=lambda x: (x['start_datetime'], x['row_index']))
    
    earliest = availability_records[0]
    
    logger.info(f"Earliest available slot:")
    logger.info(f"  CS Manager: {earliest['cs_manager']}")
    logger.info(f"  Date: {earliest['available_date']}")
    logger.info(f"  Time: {earliest['available_time']}")
    logger.info(f"  DateTime: {earliest['start_datetime']}")
    
    print(f"\nEarliest available slot found:", flush=True)
    print(f"  CS Manager: {earliest['cs_manager']}", flush=True)
    print(f"  Date: {earliest['available_date']}", flush=True)
    print(f"  Time: {earliest['available_time']}", flush=True)
    
    return earliest


def _send_admin_notification(admin_email: str, subject: str, message: str):
    """
    Send admin notification about CS Manager configuration issues.
    
    This is a simple logger-based notification for now.
    Future: Could integrate with email API or Slack notifications.
    
    Args:
        admin_email: Admin email address
        subject: Notification subject
        message: Notification message
    """
    logger.warning(f"ADMIN NOTIFICATION: {subject}")
    logger.warning(f"  To: {admin_email}")
    logger.warning(f"  Message: {message}")
    
    print(f"\n⚠️  ADMIN NOTIFICATION: {subject}", flush=True)
    print(f"   To: {admin_email}", flush=True)
    print(f"   Message: {message}\n", flush=True)
    
    # TODO: Implement actual email or Slack notification
    # For now, just log it so admin can see in console/logs


# Note: We no longer mark slots as "TAKEN" since they are reusable weekly patterns
# The calendar free/busy check handles actual availability


def match_client_to_csm(
    client_time_slots: List[Dict[str, str]],
    csm_patterns: List[Dict],
    service_account_file: str
) -> Optional[Dict]:
    """
    Match client's preferred time slots with CSM availability patterns.
    
    Algorithm:
    1. First tries to find EXACT match for client slot 1
    2. Then tries EXACT match for client slot 2
    3. If no exact matches, finds closest time on same day for both slots
    4. Selects the closest match
    5. Checks calendar free/busy for the matched slot
    6. Returns matched CSM and slot details
    
    Args:
        client_time_slots: List of 2 client preferred slots, each with 'day' and 'time_range'
                          e.g., [{'day': 'Monday', 'time_range': '9:00 AM - 10:00 AM'}, ...]
        csm_patterns: List of CSM weekly availability patterns from read_availability_sheet()
        service_account_file: Path to service account JSON file
        
    Returns:
        Dict with matched CSM and slot details, or None if no match found
    """
    from Phase_3.calendar_freebusy import check_calendar_free
    import random
    
    logger.info("=" * 60)
    logger.info("MATCHING CLIENT SLOTS WITH CSM AVAILABILITY")
    logger.info("=" * 60)
    
    print("\n" + "=" * 80, flush=True)
    print("MATCHING CLIENT SLOTS WITH CSM AVAILABILITY", flush=True)
    print("=" * 80, flush=True)
    
    if not client_time_slots or len(client_time_slots) < 2:
        logger.error("Client must provide 2 time slots")
        print("ERROR: Client must provide 2 time slots", flush=True)
        return None
    
    if not csm_patterns:
        logger.error("No CSM availability patterns found")
        print("ERROR: No CSM availability patterns found", flush=True)
        return None
    
    # Parse client slots
    client_slot_1 = client_time_slots[0]
    client_slot_2 = client_time_slots[1]
    
    logger.info(f"Client Slot 1: {client_slot_1['day']} {client_slot_1['time_range']}")
    logger.info(f"Client Slot 2: {client_slot_2['day']} {client_slot_2['time_range']}")
    print(f"\nClient Preferences:", flush=True)
    print(f"  Slot 1: {client_slot_1['day']} {client_slot_1['time_range']}", flush=True)
    print(f"  Slot 2: {client_slot_2['day']} {client_slot_2['time_range']}", flush=True)
    
    # Try exact matches first - check ALL CSMs for both slots before moving to closest match
    print(f"\n[STEP 1] Checking ALL CSMs for exact matches...", flush=True)
    logger.info("Step 1: Checking ALL CSMs for exact matches")
    
    # Collect all exact matches from both slots
    all_exact_matches = []
    
    # Check slot 1 for exact matches across all CSMs
    exact_matches_slot1 = _find_all_exact_matches(client_slot_1, csm_patterns, service_account_file, slot_number=1)
    all_exact_matches.extend(exact_matches_slot1)
    
    # Check slot 2 for exact matches across all CSMs
    exact_matches_slot2 = _find_all_exact_matches(client_slot_2, csm_patterns, service_account_file, slot_number=2)
    all_exact_matches.extend(exact_matches_slot2)
    
    # If we found any exact matches with available calendars, use the best one
    if all_exact_matches:
        logger.info(f"Found {len(all_exact_matches)} exact match(es) with available calendars")
        print(f"\n[OK] Found {len(all_exact_matches)} exact match(es) with available calendars", flush=True)
        
        # Apply tie-breaker if multiple exact matches
        if len(all_exact_matches) > 1:
            selected = _apply_tiebreaker(all_exact_matches)
        else:
            selected = all_exact_matches[0]
        
        logger.info(f"[OK] EXACT MATCH SELECTED: {selected['cs_manager']} - {selected['matched_day']} {selected['matched_time_range']}")
        print(f"\n[OK] EXACT MATCH SELECTED!", flush=True)
        print(f"  CSM: {selected['cs_manager']}", flush=True)
        print(f"  Day: {selected['matched_day']}", flush=True)
        print(f"  Meeting Time: {selected['matched_time_range']} (CLIENT's preferred time)", flush=True)
        print(f"  CSM Pattern: {selected['available_time']} (exact match!)", flush=True)
        print(f"  Next Meeting: {selected['start_datetime'].strftime('%Y-%m-%d %I:%M %p %Z')}", flush=True)
        
        return selected
    
    # No exact matches found, find closest times
    print(f"\n[STEP 2] No exact matches available. Finding closest available times...", flush=True)
    logger.info("Step 2: Finding closest available times")
    
    closest_match = _find_closest_match(client_time_slots, csm_patterns, service_account_file)
    
    return closest_match


def _find_all_exact_matches(
    client_slot: Dict[str, str],
    csm_patterns: List[Dict],
    service_account_file: str,
    slot_number: int
) -> List[Dict]:
    """Find ALL CSMs with exact day+time match for a client slot and check their availability."""
    from Phase_3.calendar_freebusy import check_calendar_free
    
    client_day = client_slot['day'].strip().lower()
    client_time_range = client_slot['time_range'].strip()
    
    # Parse client time range
    client_time_parsed = parse_time(client_time_range)
    if not client_time_parsed:
        logger.warning(f"Could not parse client time range: {client_time_range}")
        return None
    
    client_start_time, client_end_time = client_time_parsed
    
    logger.info(f"Looking for exact match: {client_day} {client_time_range}")
    print(f"  Checking client slot {slot_number}: {client_day.capitalize()} {client_time_range}...", flush=True)
    
    # Find CSMs with matching day and time
    exact_matches = []
    for pattern in csm_patterns:
        pattern_day = pattern['day_of_week'].lower()
        pattern_start_time = pattern['start_time']
        pattern_end_time = pattern['end_time']
        
        # Check if day and time match exactly
        if (pattern_day == client_day and 
            pattern_start_time == client_start_time and 
            pattern_end_time == client_end_time):
            exact_matches.append(pattern)
    
    if not exact_matches:
        print(f"    No CSMs have exact match for slot {slot_number}", flush=True)
        logger.info(f"No CSMs have exact match for client slot {slot_number}")
        return []
    
    logger.info(f"Found {len(exact_matches)} CSM(s) with exact day+time match for slot {slot_number}")
    print(f"    Found {len(exact_matches)} CSM(s) with exact day+time match!", flush=True)
    
    # Calculate client's requested duration
    client_duration_minutes = (client_end_time.hour * 60 + client_end_time.minute) - (client_start_time.hour * 60 + client_start_time.minute)
    
    # Check calendar availability for each match
    available_matches = []
    for pattern in exact_matches:
        # For exact matches, use CLIENT's requested time (both time and duration)
        # This prioritizes the client's preference
        next_occurrence = get_next_weekday(pattern['day_of_week_num'])
        start_datetime = EST.localize(
            datetime.combine(next_occurrence.date(), client_start_time)
        )
        end_datetime = EST.localize(
            datetime.combine(next_occurrence.date(), client_end_time)
        )
        
        # Check if calendar is free for the full client-requested duration
        print(f"    Checking {pattern['cs_manager']}'s calendar...", flush=True, end='')
        is_free = check_calendar_free(
            service_account_file,
            pattern['cs_manager_calendar_id'],
            start_datetime,
            end_datetime
        )
        
        if is_free:
            print(" [AVAILABLE]", flush=True)
            available_matches.append({
                **pattern,
                'matched_slot_number': slot_number,
                'matched_day': client_day.capitalize(),
                'matched_time_range': client_time_range,
                'start_datetime': start_datetime,
                'end_datetime': end_datetime,
                'duration_minutes': client_duration_minutes,
                'using_client_time': True
            })
        else:
            print(" [BUSY]", flush=True)
    
    if not available_matches:
        logger.info(f"All CSMs with exact match for slot {slot_number} are busy on their calendars")
        print(f"    All CSMs with exact match for slot {slot_number} are busy or not accessible", flush=True)
        return []
    
    # Return all available exact matches for this slot
    logger.info(f"Found {len(available_matches)} available exact match(es) for slot {slot_number}")
    print(f"    Found {len(available_matches)} available exact match(es) for slot {slot_number}!", flush=True)
    
    return available_matches


def _find_closest_match(
    client_time_slots: List[Dict[str, str]],
    csm_patterns: List[Dict],
    service_account_file: str
) -> Optional[Dict]:
    """Find closest time match on same day for client slots."""
    from Phase_3.calendar_freebusy import check_calendar_free
    
    candidates = []
    
    for slot_idx, client_slot in enumerate(client_time_slots, 1):
        client_day = client_slot['day'].strip().lower()
        client_time_range = client_slot['time_range'].strip()
        
        # Parse client time
        client_time_parsed = parse_time(client_time_range)
        if not client_time_parsed:
            continue
        
        client_start_time, client_end_time = client_time_parsed
        
        print(f"  Checking alternatives for slot {slot_idx}: {client_day.capitalize()} {client_time_range}...", flush=True)
        logger.info(f"Finding closest matches for client slot {slot_idx}: {client_day} {client_time_range}")
        
        # Find CSMs available on the same day
        same_day_patterns = [p for p in csm_patterns if p['day_of_week'].lower() == client_day]
        
        if not same_day_patterns:
            print(f"    No CSMs available on {client_day.capitalize()}", flush=True)
            logger.info(f"No CSMs available on {client_day}")
            continue
        
        print(f"    Found {len(same_day_patterns)} CSM(s) available on {client_day.capitalize()}", flush=True)
        
        # Calculate time difference for each pattern
        for pattern in same_day_patterns:
            # Calculate minutes difference between client preferred time and CSM time
            client_minutes = client_start_time.hour * 60 + client_start_time.minute
            csm_minutes = pattern['start_time'].hour * 60 + pattern['start_time'].minute
            time_diff_minutes = abs(client_minutes - csm_minutes)
            
            # Calculate client's requested duration
            client_duration_minutes = (client_end_time.hour * 60 + client_end_time.minute) - (client_start_time.hour * 60 + client_start_time.minute)
            
            # Use CLIENT's requested day, time, and duration (client comes first!)
            # CSM pattern just indicates they're available on this day
            next_occurrence = get_next_weekday(pattern['day_of_week_num'])
            start_datetime = EST.localize(
                datetime.combine(next_occurrence.date(), client_start_time)
            )
            end_datetime = EST.localize(
                datetime.combine(next_occurrence.date(), client_end_time)
            )
            
            # Check calendar availability for the full client-requested duration
            is_free = check_calendar_free(
                service_account_file,
                pattern['cs_manager_calendar_id'],
                start_datetime,
                end_datetime
            )
            
            if is_free:
                candidates.append({
                    **pattern,
                    'matched_slot_number': slot_idx,
                    'matched_day': client_day.capitalize(),
                    'client_requested_time': client_time_range,
                    'csm_available_time': pattern['available_time'],
                    'time_diff_minutes': time_diff_minutes,
                    'start_datetime': start_datetime,
                    'end_datetime': end_datetime,
                    'duration_minutes': client_duration_minutes,
                    'using_client_time': True  # Flag to indicate we're using client's exact time
                })
                logger.debug(f"  Candidate: {pattern['cs_manager']} - CSM available on {pattern['day_of_week']}, booking at CLIENT's time: {client_time_range}")
    
    if not candidates:
        logger.warning("No available CSMs found for any client slot")
        print(f"\n[ERROR] No available CSMs found for any requested time", flush=True)
        return None
    
    # Sort by time difference (closest first)
    candidates.sort(key=lambda x: x['time_diff_minutes'])
    
    # Get all candidates with the smallest time difference
    min_diff = candidates[0]['time_diff_minutes']
    closest_candidates = [c for c in candidates if c['time_diff_minutes'] == min_diff]
    
    logger.info(f"Found {len(closest_candidates)} candidate(s) with minimum time difference: {min_diff} minutes")
    print(f"\n  Found {len(closest_candidates)} CSM(s) with closest available time ({min_diff} min difference)", flush=True)
    
    # Apply tie-breaker
    if len(closest_candidates) > 1:
        selected = _apply_tiebreaker(closest_candidates)
    else:
        selected = closest_candidates[0]
    
    logger.info(f"[OK] MATCH FOUND: {selected['cs_manager']} - {selected['matched_day']} {selected['client_requested_time']}")
    print(f"\n[OK] MATCH FOUND!", flush=True)
    print(f"  CSM: {selected['cs_manager']}", flush=True)
    print(f"  Day: {selected['matched_day']}", flush=True)
    print(f"  Meeting Time: {selected['client_requested_time']} (CLIENT's preferred time)", flush=True)
    print(f"  CSM Pattern: {selected['csm_available_time']} (CSM is available on {selected['matched_day']}s)", flush=True)
    print(f"  Next Meeting: {selected['start_datetime'].strftime('%Y-%m-%d %I:%M %p %Z')}", flush=True)
    
    return selected


def _apply_tiebreaker(candidates: List[Dict]) -> Dict:
    """Apply tie-breaker logic: prefer CSM with least assignments, then random."""
    import random
    
    logger.info(f"Applying tie-breaker for {len(candidates)} candidates")
    
    # Get assignment counts for each CSM
    csm_assignments = {}
    for candidate in candidates:
        csm_email = candidate['cs_manager_email']
        if csm_email not in csm_assignments:
            csm_assignments[csm_email] = get_csm_assignment_count(csm_email)
    
    # Find minimum assignment count
    min_assignments = min(csm_assignments.values())
    
    # Filter candidates with minimum assignments
    least_assigned = [c for c in candidates if csm_assignments[c['cs_manager_email']] == min_assignments]
    
    if len(least_assigned) == 1:
        logger.info(f"Tie-breaker: Selected {least_assigned[0]['cs_manager']} (least assignments: {min_assignments})")
        print(f"    Selected {least_assigned[0]['cs_manager']} (least assigned: {min_assignments} meetings)", flush=True)
        return least_assigned[0]
    
    # Still tied, select randomly
    selected = random.choice(least_assigned)
    logger.info(f"Tie-breaker: Random selection - {selected['cs_manager']}")
    print(f"    Randomly selected {selected['cs_manager']} from {len(least_assigned)} equally available CSMs", flush=True)
    return selected


def get_csm_assignment_count(csm_email: str) -> int:
    """
    Get the number of currently assigned recurring meetings for a CSM.
    
    For now, reads from cs_manager_config.json.
    Future: Could query Google Calendar API to count actual recurring meetings.
    
    Args:
        csm_email: CSM email address
        
    Returns:
        Number of assigned recurring meetings
    """
    try:
        import json
        config_path = os.path.join(os.path.dirname(__file__), 'cs_manager_config.json')
        
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        for csm in config.get('cs_managers', []):
            if csm.get('calendar_id') == csm_email:
                return csm.get('assigned_meetings', 0)
        
        # Not found, default to 0
        return 0
        
    except Exception as e:
        logger.warning(f"Could not read assignment count for {csm_email}: {e}")
        return 0


def update_csm_assignment_count(csm_email: str, increment: int = 1):
    """
    Update the assignment count for a CSM.
    
    Args:
        csm_email: CSM email address
        increment: Number to add to current count (default 1)
    """
    try:
        import json
        config_path = os.path.join(os.path.dirname(__file__), 'cs_manager_config.json')
        
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        # Find and update the CSM
        updated = False
        for csm in config.get('cs_managers', []):
            if csm.get('calendar_id') == csm_email:
                current_count = csm.get('assigned_meetings', 0)
                csm['assigned_meetings'] = current_count + increment
                updated = True
                logger.info(f"Updated {csm_email} assignment count: {current_count} -> {csm['assigned_meetings']}")
                break
        
        if updated:
            # Write back to file
            with open(config_path, 'w') as f:
                json.dump(config, f, indent=2)
            logger.info(f"Assignment count updated for {csm_email}")
        else:
            logger.warning(f"CSM {csm_email} not found in config, could not update assignment count")
            
    except Exception as e:
        logger.error(f"Failed to update assignment count for {csm_email}: {e}")
        # Non-fatal error, continue

