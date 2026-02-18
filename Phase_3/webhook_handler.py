"""
Webhook handler for GoHighLevel onboarding form submissions.

Parses GHL webhook payload and extracts client information and preferred meeting slots.
"""
import logging
from typing import Dict, Optional, List

logger = logging.getLogger(__name__)


def parse_onboarding_form_payload(payload: Dict) -> Optional[Dict]:
    """
    Parse GoHighLevel onboarding form webhook payload.
    
    Expected GHL form fields:
    - Email (or similar field for POC email)
    - Preferred Weekly CS Meeting Day slot 1 (EST)
    - Preferred Weekly CS Meeting Time slot 1 (EST)
    - Preferred Weekly CS Meeting Day slot 2 (EST)
    - Preferred Weekly CS Meeting Time slot 2 (EST)
    - Business Time Zone (informational only)
    - Client Business Name (or similar)
    - PoC #1 - Full Name (or similar)
    
    Args:
        payload: GHL webhook payload dict
        
    Returns:
        Parsed data dict with client info and time slots, or None if parsing fails
    """
    logger.info("=" * 60)
    logger.info("PARSING GHL ONBOARDING FORM PAYLOAD")
    logger.info("=" * 60)
    
    print("\n" + "=" * 80, flush=True)
    print("PARSING GHL ONBOARDING FORM PAYLOAD", flush=True)
    print("=" * 80, flush=True)
    
    try:
        # GHL typically sends form data in various formats
        # Common patterns: payload directly has fields, or nested in 'submission', 'data', etc.
        
        # Try to find the form data
        form_data = _extract_form_data(payload)
        
        if not form_data:
            logger.error("Could not find form data in payload")
            print("ERROR: Could not find form data in webhook payload", flush=True)
            return None
        
        logger.debug(f"Form data keys: {list(form_data.keys())}")
        
        # Extract client information
        client_email = _extract_field(form_data, [
            'email', 'Email', 'client_email', 'Client Email',
            'poc_email', 'POC Email', 'contact_email'
        ])
        
        client_name = _extract_field(form_data, [
            'poc_1_full_name', 'PoC #1 - Full Name', 'POC #1 - Full Name',
            'full_name', 'Full Name', 'client_name', 'Client Name',
            'name', 'Name', 'contact_name', 'Contact Name'
        ])
        
        company_name = _extract_field(form_data, [
            'client_business_name', 'Client Business Name',
            'business_name', 'Business Name',
            'company_name', 'Company Name',
            'company', 'Company'
        ])
        
        # Extract time slots
        slot_1_day = _extract_field(form_data, [
            'preferred_weekly_cs_meeting_day_slot_1_est',
            'Preferred Weekly CS Meeting Day slot 1 (EST)',
            'preferred_day_1', 'Preferred Day 1',
            'meeting_day_1', 'day_1'
        ])
        
        slot_1_time = _extract_field(form_data, [
            'preferred_weekly_cs_meeting_time_slot_1_est',
            'Preferred Weekly CS Meeting Time slot 1 (EST)',
            'preferred_time_1', 'Preferred Time 1',
            'meeting_time_1', 'time_1'
        ])
        
        slot_2_day = _extract_field(form_data, [
            'preferred_weekly_cs_meeting_day_slot_2_est',
            'Preferred Weekly CS Meeting Day slot 2 (EST)',
            'preferred_day_2', 'Preferred Day 2',
            'meeting_day_2', 'day_2'
        ])
        
        slot_2_time = _extract_field(form_data, [
            'preferred_weekly_cs_meeting_time_slot_2_est',
            'Preferred Weekly CS Meeting Time slot 2 (EST)',
            'preferred_time_2', 'Preferred Time 2',
            'meeting_time_2', 'time_2'
        ])
        
        # Business timezone (informational only, all times should be in EST)
        business_timezone = _extract_field(form_data, [
            'business_time_zone', 'Business Time Zone',
            'timezone', 'Timezone', 'time_zone'
        ])
        
        # Validate required fields
        if not client_email:
            logger.error("Client email not found in form data")
            print("ERROR: Client email is required but not found in form", flush=True)
            return None
        
        if not client_name:
            logger.warning("Client name not found, using email as name")
            client_name = client_email.split('@')[0]
        
        if not company_name:
            logger.warning("Company name not found, using 'Unknown Company'")
            company_name = "Unknown Company"
        
        if not (slot_1_day and slot_1_time):
            logger.error("Time slot 1 is incomplete")
            print("ERROR: Time slot 1 (day and time) is required", flush=True)
            return None
        
        if not (slot_2_day and slot_2_time):
            logger.error("Time slot 2 is incomplete")
            print("ERROR: Time slot 2 (day and time) is required", flush=True)
            return None
        
        # Build parsed data
        parsed_data = {
            'client_email': client_email.strip(),
            'client_name': client_name.strip(),
            'company_name': company_name.strip(),
            'business_timezone': business_timezone.strip() if business_timezone else 'EST',
            'time_slots': [
                {
                    'day': slot_1_day.strip(),
                    'time_range': slot_1_time.strip()
                },
                {
                    'day': slot_2_day.strip(),
                    'time_range': slot_2_time.strip()
                }
            ]
        }
        
        logger.info("Successfully parsed onboarding form:")
        logger.info(f"  Client: {client_name}")
        logger.info(f"  Company: {company_name}")
        logger.info(f"  Email: {client_email}")
        logger.info(f"  Slot 1: {slot_1_day} {slot_1_time}")
        logger.info(f"  Slot 2: {slot_2_day} {slot_2_time}")
        
        print(f"\nExtracted Client Information:", flush=True)
        print(f"  Name: {client_name}", flush=True)
        print(f"  Company: {company_name}", flush=True)
        print(f"  Email: {client_email}", flush=True)
        print(f"  Business Timezone: {parsed_data['business_timezone']}", flush=True)
        print(f"\nPreferred Meeting Slots (EST):", flush=True)
        print(f"  Slot 1: {slot_1_day} {slot_1_time}", flush=True)
        print(f"  Slot 2: {slot_2_day} {slot_2_time}", flush=True)
        
        return parsed_data
        
    except Exception as e:
        logger.error(f"Error parsing onboarding form payload: {e}", exc_info=True)
        print(f"ERROR: Failed to parse form payload: {e}", flush=True)
        return None


def _extract_form_data(payload: Dict) -> Optional[Dict]:
    """
    Extract form data from GHL webhook payload.
    
    GHL can send data in different structures depending on configuration:
    - Direct: payload itself contains the fields
    - Nested: payload['submission'], payload['data'], payload['form_data'], etc.
    """
    # Try common GHL payload structures
    if payload.get('submission'):
        return payload['submission']
    
    if payload.get('data'):
        return payload['data']
    
    if payload.get('form_data'):
        return payload['form_data']
    
    if payload.get('formData'):
        return payload['formData']
    
    # Check if payload itself has form-like fields
    # Look for email field as indicator
    potential_email_fields = ['email', 'Email', 'client_email', 'contact_email']
    if any(field in payload for field in potential_email_fields):
        return payload
    
    # Return payload as-is and let field extraction handle it
    return payload


def _extract_field(data: Dict, field_names: List[str]) -> Optional[str]:
    """
    Extract a field from form data, trying multiple possible field names.
    
    Args:
        data: Form data dict
        field_names: List of possible field names to try
        
    Returns:
        Field value as string, or None if not found
    """
    for field_name in field_names:
        # Try exact match
        if field_name in data:
            value = data[field_name]
            if value:
                return str(value)
        
        # Try case-insensitive match
        for key in data.keys():
            if key.lower() == field_name.lower():
                value = data[key]
                if value:
                    return str(value)
        
        # Try with underscores replaced by spaces
        field_name_spaced = field_name.replace('_', ' ')
        if field_name_spaced in data:
            value = data[field_name_spaced]
            if value:
                return str(value)
    
    return None


def validate_time_slot_format(day: str, time_range: str) -> bool:
    """
    Validate that day and time_range are in expected formats.
    
    Args:
        day: Day of week (e.g., "Monday")
        time_range: Time range (e.g., "9:00 AM - 10:00 AM")
        
    Returns:
        True if valid, False otherwise
    """
    # Validate day
    valid_days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
    if day.lower() not in valid_days:
        logger.warning(f"Invalid day: {day}")
        return False
    
    # Validate time range format (basic check)
    if '-' not in time_range:
        logger.warning(f"Invalid time range format (missing '-'): {time_range}")
        return False
    
    # Check for AM/PM
    time_upper = time_range.upper()
    if 'AM' not in time_upper and 'PM' not in time_upper:
        logger.warning(f"Time range should include AM/PM: {time_range}")
        return False
    
    return True

