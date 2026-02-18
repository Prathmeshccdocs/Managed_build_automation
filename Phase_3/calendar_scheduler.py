"""
Google Calendar operations for scheduling meetings.
"""
import logging
from typing import Optional, Dict, List
from datetime import datetime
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
    'https://www.googleapis.com/auth/calendar.events'
]

# Note: We no longer use a shared team calendar
# Instead, we create events directly in each CS Manager's personal calendar
# The CS Manager's email is used as the calendar ID


def get_calendar_service(service_account_file: str, delegated_user_email: str = None):
    """
    Create and return Google Calendar API service.
    
    Args:
        service_account_file: Path to service account JSON file
        delegated_user_email: Email of user to impersonate (for Domain-Wide Delegation)
        
    Returns:
        Google Calendar API service instance
    """
    logger.debug(f"Loading service account from: {service_account_file}")
    
    credentials = service_account.Credentials.from_service_account_file(
        service_account_file,
        scopes=SCOPES
    )
    
    # If delegated user is specified, use Domain-Wide Delegation
    if delegated_user_email:
        logger.debug(f"Using Domain-Wide Delegation to impersonate: {delegated_user_email}")
        credentials = credentials.with_subject(delegated_user_email)
    
    service = build('calendar', 'v3', credentials=credentials)
    logger.debug("Google Calendar API service initialized")
    
    return service


@with_retry(max_retries=3, retry_delay=2.0)
def create_meeting(
    service_account_file: str,
    client_name: str,
    company_name: str,
    client_email: str,
    cs_manager_name: str,
    cs_manager_email: str,
    cs_manager_calendar_id: str,
    start_datetime: datetime,
    end_datetime: datetime,
    meeting_duration_minutes: int = 30,
    recurring: bool = True,
    dry_run: bool = False
) -> Optional[Dict[str, str]]:
    """
    Create a Google Calendar meeting in the CS Manager's personal calendar.
    
    The event is created directly in the CS Manager's calendar, making them
    the organizer automatically. The client is invited as an attendee.
    
    By default, creates a RECURRING weekly event at the specified day/time.
    
    Args:
        service_account_file: Path to service account JSON file
        client_name: Client's name
        company_name: Company name
        client_email: Client's email address
        cs_manager_name: CS Manager's name
        cs_manager_email: CS Manager's email address
        cs_manager_calendar_id: CS Manager's calendar ID (REQUIRED for calendar creation)
        start_datetime: Meeting start time (timezone-aware datetime)
        end_datetime: Meeting end time (timezone-aware datetime)
        meeting_duration_minutes: Meeting duration in minutes (default 30)
        recurring: If True, create weekly recurring event (default True)
        dry_run: If True, skip actual creation
        
    Returns:
        Dictionary with meeting info or None on failure
    """
    logger.info("=" * 60)
    logger.info("Creating Google Calendar Meeting")
    logger.info("=" * 60)
    logger.info(f"Client: {client_name} ({client_email})")
    logger.info(f"Company: {company_name}")
    logger.info(f"CS Manager: {cs_manager_name}")
    logger.info(f"Start: {start_datetime}")
    logger.info(f"End: {end_datetime}")
    
    print("\n" + "=" * 80, flush=True)
    print("CREATING GOOGLE CALENDAR MEETING", flush=True)
    print("=" * 80, flush=True)
    print(f"Client: {client_name} ({company_name})", flush=True)
    print(f"CS Manager: {cs_manager_name}", flush=True)
    print(f"Time: {start_datetime.strftime('%B %d, %Y at %I:%M %p %Z')}", flush=True)
    print(f"Duration: {meeting_duration_minutes} minutes", flush=True)
    if recurring:
        print(f"Recurrence: Weekly (every {start_datetime.strftime('%A')})", flush=True)
    
    # Validate CS Manager calendar ID is present
    if not cs_manager_calendar_id:
        logger.error("CS Manager calendar ID is required but not provided")
        print("ERROR: CS Manager calendar ID is required to create calendar event", flush=True)
        return None
    
    if dry_run:
        logger.info("[DRY RUN] Would create calendar event in CS Manager's calendar")
        print(f"[DRY RUN] {'Recurring' if recurring else 'One-time'} event would be created in {cs_manager_name}'s calendar", flush=True)
        print(f"  Calendar ID: {cs_manager_calendar_id}", flush=True)
        print(f"  Note: CSM will manually send meeting invite to client", flush=True)
        return {
            "event_id": "DRY_RUN_EVENT_ID",
            "event_link": "https://calendar.google.com/calendar/event?eid=DRY_RUN",
            "summary": f"Weekly Check-in: {company_name}",
            "start": start_datetime.isoformat(),
            "end": end_datetime.isoformat(),
            "cs_manager_calendar": cs_manager_calendar_id,
            "recurring": recurring
        }
    
    try:
        calendar_service = get_calendar_service(service_account_file)
        
        # Build event details
        summary = f"Weekly Check-in: {company_name}"
        description = f"""Weekly check-in meeting with {company_name}.

Client: {client_name}
Email: {client_email}
CS Manager: {cs_manager_name}

This meeting was automatically scheduled by the CCDocs automation system.
"""
        
        # Event body - simple calendar event (no attendees, no meeting invite)
        # CSM will manually create meeting invite for client
        event = {
            'summary': summary,
            'description': description,
            'start': {
                'dateTime': start_datetime.isoformat(),
                'timeZone': 'America/New_York'  # EST timezone
            },
            'end': {
                'dateTime': end_datetime.isoformat(),
                'timeZone': 'America/New_York'  # EST timezone
            },
            'reminders': {
                'useDefault': False,
                'overrides': [
                    {'method': 'email', 'minutes': 24 * 60},  # 1 day before
                    {'method': 'popup', 'minutes': 30},  # 30 minutes before
                ],
            }
        }
        
        # Add recurrence rule if this is a recurring meeting
        if recurring:
            # RRULE for weekly recurrence with no end date (RFC 5545 format)
            # FREQ=WEEKLY means repeat weekly on the same day forever
            event['recurrence'] = [
                'RRULE:FREQ=WEEKLY'
            ]
            logger.info(f"Event will recur weekly on {start_datetime.strftime('%A')}s (no end date)")
            print(f"  Recurrence: Every {start_datetime.strftime('%A')} (recurring forever)", flush=True)
        
        logger.info(f"Creating event in CS Manager's calendar: {cs_manager_calendar_id}")
        print(f"\nCreating event in {cs_manager_name}'s calendar...", flush=True)
        print(f"  Calendar ID: {cs_manager_calendar_id}", flush=True)
        
        # Create the event in CS Manager's personal calendar
        # Using their calendar ID (from cs_manager_config.json)
        # Simple calendar event - CSM will manually create meeting invite for client
        try:
            created_event = calendar_service.events().insert(
                calendarId=cs_manager_calendar_id,  # Use CS Manager's calendar ID
                body=event,
                sendUpdates='none'  # Don't send any notifications
            ).execute()
        except HttpError as e:
            error_str = str(e)
            if 'notFound' in error_str or 'Not Found' in error_str or 'forbidden' in error_str.lower():
                logger.error(f"CS Manager calendar not accessible: {cs_manager_calendar_id}")
                print(f"  ERROR: Cannot access {cs_manager_name}'s calendar", flush=True)
                print(f"  Calendar ID: {cs_manager_calendar_id}", flush=True)
                print(f"  Please ensure:", flush=True)
                print(f"    1. {cs_manager_name} has shared their calendar with the service account", flush=True)
                print(f"    2. Service account has 'Make changes to events' permission", flush=True)
                return None
            else:
                raise
        
        event_id = created_event.get('id')
        event_link = created_event.get('htmlLink')
        
        logger.info(f"Calendar event created successfully!")
        logger.info(f"  Event ID: {event_id}")
        logger.info(f"  Calendar Link: {event_link}")
        
        print(f"\nSUCCESS: {'Recurring' if recurring else 'One-time'} calendar event created!", flush=True)
        print(f"  Event ID: {event_id}", flush=True)
        print(f"  Calendar Link: {event_link}", flush=True)
        print(f"\nEvent details:", flush=True)
        print(f"  CS Manager: {cs_manager_name} ({cs_manager_email})", flush=True)
        print(f"  Client: {client_name} ({client_email})", flush=True)
        print(f"  Time: {start_datetime.strftime('%B %d, %Y at %I:%M %p %Z')}", flush=True)
        if recurring:
            print(f"  Recurring: Every {start_datetime.strftime('%A')} (no end date)", flush=True)
        print(f"\n[NOTE] CSM will manually send meeting invite to client", flush=True)
        
        return {
            "event_id": event_id,
            "event_link": event_link,
            "summary": summary,
            "start": start_datetime.isoformat(),
            "end": end_datetime.isoformat(),
            "recurring": recurring
        }
        
    except HttpError as e:
        logger.error(f"HTTP error creating calendar meeting: {e}")
        logger.error(f"Error details: {e.content.decode('utf-8') if e.content else 'No details'}")
        print(f"\nERROR: Could not create calendar meeting: {e}", flush=True)
        return None
        
    except Exception as e:
        logger.error(f"Unexpected error creating calendar meeting: {e}", exc_info=True)
        print(f"\nERROR: Failed to create calendar meeting: {e}", flush=True)
        return None


def list_calendars(service_account_file: str) -> Optional[List[Dict[str, str]]]:
    """
    List all calendars accessible by the service account.
    
    Useful for finding the team calendar ID.
    
    Args:
        service_account_file: Path to service account JSON file
        
    Returns:
        List of calendar info dictionaries or None on failure
    """
    logger.info("Listing accessible calendars...")
    
    try:
        calendar_service = get_calendar_service(service_account_file)
        
        calendar_list = calendar_service.calendarList().list().execute()
        calendars = calendar_list.get('items', [])
        
        logger.info(f"Found {len(calendars)} calendars")
        
        for cal in calendars:
            logger.info(f"  - {cal.get('summary')} (ID: {cal.get('id')})")
        
        return calendars
        
    except HttpError as e:
        logger.error(f"HTTP error listing calendars: {e}")
        return None
        
    except Exception as e:
        logger.error(f"Error listing calendars: {e}")
        return None

