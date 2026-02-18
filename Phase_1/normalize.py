"""
Normalize GHL webhook payload to canonical format.
"""
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


def normalize_bool(value: Any) -> bool:
    """
    Convert various truthy values to boolean.
    
    Args:
        value: Input value (can be string, bool, int, etc.)
        
    Returns:
        True if value is in {"yes", "true", "on", "1"} (case-insensitive), else False
    """
    if isinstance(value, bool):
        return value
    
    if isinstance(value, (int, float)):
        return value == 1
    
    if isinstance(value, str):
        return value.lower().strip() in {"yes", "true", "on", "1"}
    
    return False


def first_or_none(value: Any) -> Optional[str]:
    """
    Extract first element from array or return string as-is.
    
    For signature fields (dict with 'url' and 'meta'), extracts the URL.
    
    Args:
        value: Input value (can be list, string, dict, or other)
        
    Returns:
        First element if list/array, URL if signature dict, the value as string if not, or empty string if None
    """
    if value is None:
        return ""
    
    # Handle signature fields (dict with 'url' key)
    if isinstance(value, dict):
        if 'url' in value:
            return value['url']
        return ""
    
    if isinstance(value, list):
        return value[0] if len(value) > 0 else ""
    
    return str(value)


def safe_get(payload: Dict[str, Any], *keys: str) -> Any:
    """
    Try multiple keys and return the first non-empty value.
    
    Args:
        payload: The payload dictionary
        *keys: Variable number of key names to try
        
    Returns:
        First non-empty value found, or empty string
    """
    for key in keys:
        value = payload.get(key)
        if value not in (None, "", [], {}):
            return value
    return ""


def map_payload_to_canonical(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Map GHL webhook payload to canonical format.
    
    Expected canonical format:
    {
        "client_name": string,
        "company_name": string,
        "email": string,
        "payment_received": bool,
        "invoice_file_url": string,
        "contract_signed": bool,
        "contract_file_url": string,
        "signature_text": string,
        "call_center_type": string
    }
    
    Args:
        payload: Raw GHL webhook JSON payload
        
    Returns:
        Canonical dictionary with normalized fields
    """
    logger.debug("Normalizing GHL payload")
    
    # Extract client name - PRIORITIZE custom form fields over contact profile
    # Contact profile (first_name/last_name/full_name) may have OLD data
    # Custom form fields have the CURRENT submission data
    client_name = safe_get(
        payload,
        "Client Name",  # ⭐ PRIORITY: Custom field from GHL form (current submission)
        "single_line_27ot2",  # Query Key from GHL form
        "full_name",  # Fallback: Contact profile (may be outdated)
    ).strip()
    
    if not client_name:
        first = payload.get("first_name", "").strip()
        last = payload.get("last_name", "").strip()
        client_name = f"{first} {last}".strip()
    
    logger.debug(f"Client name extracted: '{client_name}'")
    
    # Extract company name - try multiple possible field names
    company_name = safe_get(
        payload,
        "Client Company Name",  # Custom Field Name from GHL form
        "Client Company",  # Label from GHL form
        "single_line_28svq",  # Query Key from GHL form
        "Company Name",
        "company_name"
    )
    
    # Extract email
    email = payload.get("email", "").strip()
    
    # Payment received - PRIORITIZE Radio fields (actual form fields)
    # The old "Payment Recieved ?" field may exist but be empty/default
    payment_received_raw = safe_get(
        payload,
        "Radio 8tjg",   # ⭐ PRIORITY: Custom Field Name from GHL form (Screenshot 1)
        "Radio 906j",  # Alternative radio button field
        "payment_received_status",  # Query Key from GHL form
        "Payment Recieved ?",  # Fallback: Old field with typo
        "Payment Received?",
        "payment_received"
    )
    logger.debug(f"Payment received raw value: '{payment_received_raw}'")
    logger.debug(f"Payment received fields checked: Radio 8tjg, Radio 906j, payment_received_status, Payment Recieved ?, Payment Received?, payment_received")
    payment_received = normalize_bool(payment_received_raw)
    
    # Invoice file URL - handle array format
    # PRIORITY: Check actual payload data - "Invoice Reciept" has the file!
    invoice_raw = safe_get(
        payload,
        "Invoice Reciept",  # ⭐ PRIORITY: Actual field with invoice in payload (line 36)
        "File Upload 62sk",  # Alternative file upload field seen in payload (line 67)
        "Attach Invoice Receipt",  # Label from GHL form
        "File Upload 6zsk",  # Custom Field Name from GHL form (Screenshot 5)
        "invoice_file_url",
        "Payment_Invoice",
        "File Upload 7w7c"  # Contract field, not invoice
    )
    invoice_file_url = first_or_none(invoice_raw)
    
    # If not found in standard fields, check for "File Upload" or "Invoice" fields
    if not invoice_file_url:
        for key, value in payload.items():
            if ("File Upload" in key and "Invoice" in key) or ("Invoice" in key and isinstance(value, (list, str)) and value):
                invoice_file_url = first_or_none(value)
                if invoice_file_url:
                    logger.debug(f"Found invoice file in field '{key}'")
                    break
    
    logger.debug(f"Invoice file URL: '{invoice_file_url}'")
    
    # Contract signed - PRIORITIZE Radio fields (actual form fields)
    contract_signed_raw = safe_get(
        payload,
        "Radio 906j",  # ⭐ PRIORITY: Custom Field Name from GHL form (Screenshot 1)
        "Radio 8tjg",  # Alternative field (might be same as Payment Received)
        "contract_signed_status",  # Query Key from GHL form
        "Contract Signed?",  # Fallback: Old field
        "contract_signed"
    )
    logger.debug(f"Contract signed raw value: '{contract_signed_raw}'")
    logger.debug(f"Contract signed fields checked: Radio 906j, Radio 8tjg, contract_signed_status, Contract Signed?, contract_signed")
    contract_signed = normalize_bool(contract_signed_raw)
    
    # Contract file URL - handle array format
    # PRIORITY: Check actual payload data - "Contract" and "File Upload 7w7c" have files!
    contract_raw = safe_get(
        payload,
        "Contract",  # ⭐ PRIORITY: Actual field with contract in payload (line 40)
        "File Upload 7w7c",  # ⭐ PRIORITY: Custom Field Name from GHL form (line 85)
        "Upload Signed Contract",  # Label from GHL form
        "Upload signed contract",  # Older label
        "contract_file_url",
        "Signed_Contract",
        "File Upload 62sk"  # Invoice field, not contract
    )
    contract_file_url = first_or_none(contract_raw)
    
    # If not found in standard fields, check for "File Upload" fields
    if not contract_file_url:
        for key, value in payload.items():
            if "File Upload" in key or ("Upload" in key and "contract" in key.lower()):
                contract_file_url = first_or_none(value)
                if contract_file_url:
                    logger.debug(f"Found contract file in field '{key}'")
                    break
    
    logger.debug(f"Contract file URL: '{contract_file_url}'")
    
    # Signature text - handle variations with trailing space
    signature_text = safe_get(
        payload,
        "Signature ",  # With trailing space
        "Signature",
        "Signature 4swr",  # Custom Field Name from GHL form (Screenshot 7)
        "Sign",
        "signature_text"
    )
    
    # Call center type
    call_center_type = safe_get(
        payload,
        "Call Center Type",
        "call_center_type",
        "Radio 906j",  # Alternative field name from form
        "Radio 8tjg"
    )
    
    # Extract file metadata if available (for better format detection)
    invoice_metadata = None
    contract_metadata = None
    
    # Check if files have metadata (signature-style fields)
    for key, value in payload.items():
        if isinstance(value, dict) and 'meta' in value and 'url' in value:
            if 'invoice' in key.lower() or 'payment' in key.lower():
                invoice_metadata = value.get('meta', {})
            elif 'contract' in key.lower() or 'signed' in key.lower():
                contract_metadata = value.get('meta', {})
    
    canonical = {
        "client_name": client_name,
        "company_name": company_name,
        "email": email,
        "payment_received": payment_received,
        "invoice_file_url": invoice_file_url,
        "invoice_metadata": invoice_metadata,  # ⭐ NEW: For format detection
        "contract_signed": contract_signed,
        "contract_file_url": contract_file_url,
        "contract_metadata": contract_metadata,  # ⭐ NEW: For format detection
        "signature_text": signature_text,
        "call_center_type": call_center_type
    }
    
    logger.info(f"Normalized payload for client: {client_name}")
    logger.debug(f"Canonical data: {canonical}")
    
    return canonical

