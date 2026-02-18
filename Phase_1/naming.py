"""
Build standardized titles for folders and lists.
"""
import logging

logger = logging.getLogger(__name__)


def build_title(client_name: str, company_name: str = "", call_center_type: str = "") -> str:
    """
    Build standardized title for client folder/list.
    
    Format: "{Client Name} {Company Name} - Storm Appointments"
    
    Args:
        client_name: Client's full name
        company_name: Company name (optional)
        call_center_type: Type of call center (ignored, kept for backward compatibility)
        
    Returns:
        Formatted title string
    """
    # Build client part
    client_part = client_name.strip() if client_name else ""
    
    # Build company part
    company_part = company_name.strip() if company_name else ""
    
    # Combine parts
    if client_part and company_part:
        title = f"{client_part} {company_part} - Storm Appointments"
    elif client_part:
        title = f"{client_part} - Storm Appointments"
    elif company_part:
        title = f"{company_part} - Storm Appointments"
    else:
        title = "[MISSING CLIENT] - Storm Appointments"
    
    logger.debug(f"Built title: {title}")
    
    return title

