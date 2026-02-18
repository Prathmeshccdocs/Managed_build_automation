"""
Simple webhook payload capture tool for testing.

This script temporarily captures webhook payloads and saves them to files
so you can test the contract upload verification.

Usage:
1. Run this script on a different port (e.g., 8001)
2. Temporarily point your webhook to this script
3. Submit the form with contract attached
4. This will save the payload to a JSON file
5. Use test_contract_upload.py to verify the payload

OR use the existing webhook:
1. Run this in "monitor" mode to watch webhook logs
2. Submit the form
3. Extract payload from logs
"""

import json
import logging
from datetime import datetime
from pathlib import Path

try:
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    import uvicorn
except ImportError:
    print("ERROR: FastAPI not installed")
    print("Install with: pip install fastapi uvicorn")
    exit(1)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI()

# Create captures directory
CAPTURES_DIR = Path("webhook_captures")
CAPTURES_DIR.mkdir(exist_ok=True)


def save_payload(payload: dict, request_path: str) -> str:
    """Save webhook payload to file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Sanitize path for filename
    path_safe = request_path.replace("/", "_").strip("_")
    filename = f"payload_{path_safe}_{timestamp}.json"
    filepath = CAPTURES_DIR / filename
    
    with open(filepath, 'w') as f:
        json.dump(payload, f, indent=2)
    
    return str(filepath)


@app.post("/webhooks/ghl/form")
async def capture_ghl_form(request: Request):
    """Capture GHL form submission webhook."""
    body = await request.body()
    
    print("\n" + "=" * 80)
    print("WEBHOOK RECEIVED - GHL Form Submission")
    print("=" * 80)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Path: {request.url.path}")
    print(f"Size: {len(body)} bytes")
    
    try:
        payload = json.loads(body)
        
        # Save to file
        filepath = save_payload(payload, request.url.path)
        
        print(f"\nPayload saved to: {filepath}")
        print(f"Total fields: {len(payload)}")
        
        # Check for contract/invoice fields
        print("\n" + "-" * 80)
        print("FILE UPLOAD FIELDS DETECTED:")
        print("-" * 80)
        
        file_fields_found = []
        
        # Check for common file upload fields
        file_field_names = [
            "Contract",
            "Upload signed contract",
            "Signed_Contract",
            "contract_file_url",
            "Invoice Reciept",
            "Attach Invoice Receipt",
            "Payment_Invoice",
            "invoice_file_url"
        ]
        
        for field_name in file_field_names:
            if field_name in payload:
                value = payload[field_name]
                file_fields_found.append(field_name)
                print(f"  {field_name}:")
                if isinstance(value, list):
                    print(f"    Type: Array with {len(value)} item(s)")
                    for i, item in enumerate(value, 1):
                        item_preview = str(item)[:60] + "..." if len(str(item)) > 60 else str(item)
                        print(f"    [{i}] {item_preview}")
                else:
                    value_preview = str(value)[:60] + "..." if len(str(value)) > 60 else str(value)
                    print(f"    Value: {value_preview}")
        
        if not file_fields_found:
            print("  WARNING: No file upload fields detected!")
            print("  This might mean the form was submitted without files,")
            print("  or the field names are different than expected.")
        
        # Display all field names for debugging
        print("\n" + "-" * 80)
        print("ALL FIELDS IN PAYLOAD:")
        print("-" * 80)
        field_names = list(payload.keys())
        for i in range(0, len(field_names), 3):
            fields_batch = field_names[i:i+3]
            print(f"  {', '.join(fields_batch)}")
        
        print("\n" + "=" * 80)
        print("NEXT STEPS:")
        print("=" * 80)
        print(f"1. Run test script:")
        print(f"   python test_contract_upload.py --file {filepath}")
        print()
        print(f"2. Or verify file access:")
        print(f"   python test_contract_upload.py --file {filepath} --verify-access")
        print("=" * 80)
        
        # Return success response
        return JSONResponse(
            content={
                "ok": True,
                "status": "captured",
                "saved_to": filepath,
                "fields_found": file_fields_found
            },
            status_code=200
        )
        
    except Exception as e:
        print(f"\nERROR: Failed to process payload - {e}")
        import traceback
        traceback.print_exc()
        
        # Save raw body anyway
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = CAPTURES_DIR / f"payload_raw_{timestamp}.txt"
        with open(filepath, 'wb') as f:
            f.write(body)
        print(f"\nRaw body saved to: {filepath}")
        
        return JSONResponse(
            content={"ok": False, "error": str(e)},
            status_code=500
        )


@app.post("/webhooks/ghl/onboarding-form")
async def capture_onboarding_form(request: Request):
    """Capture GHL onboarding form webhook."""
    body = await request.body()
    
    print("\n" + "=" * 80)
    print("WEBHOOK RECEIVED - GHL Onboarding Form")
    print("=" * 80)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Path: {request.url.path}")
    print(f"Size: {len(body)} bytes")
    
    try:
        payload = json.loads(body)
        filepath = save_payload(payload, request.url.path)
        
        print(f"\nPayload saved to: {filepath}")
        print(f"Total fields: {len(payload)}")
        
        return JSONResponse(
            content={"ok": True, "status": "captured", "saved_to": filepath},
            status_code=200
        )
        
    except Exception as e:
        print(f"\nERROR: {e}")
        return JSONResponse(
            content={"ok": False, "error": str(e)},
            status_code=500
        )


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "running",
        "message": "Webhook payload capture tool is active",
        "endpoints": [
            "/webhooks/ghl/form",
            "/webhooks/ghl/onboarding-form"
        ]
    }


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("WEBHOOK PAYLOAD CAPTURE TOOL")
    print("=" * 80)
    print()
    print("This tool captures webhook payloads for testing.")
    print()
    print("Setup:")
    print("  1. This script will run on http://localhost:8001")
    print("  2. Payloads will be saved to: ./webhook_captures/")
    print()
    print("Usage Option 1 - Temporary Redirect:")
    print("  1. Temporarily update your webhook URL to point here")
    print("  2. Submit the form with contract file attached")
    print("  3. Check output for saved payload filename")
    print("  4. Run test_contract_upload.py on the saved file")
    print()
    print("Usage Option 2 - Monitor Existing Webhook:")
    print("  1. Let your existing webhook run normally")
    print("  2. Check logs from Phase_1/main.py for payload data")
    print("  3. Copy payload and save to file manually")
    print("  4. Run test_contract_upload.py on the saved file")
    print()
    print("=" * 80)
    print("\nStarting server on http://localhost:8001")
    print("Press Ctrl+C to stop\n")
    
    try:
        uvicorn.run(app, host="0.0.0.0", port=8001)
    except KeyboardInterrupt:
        print("\n\nServer stopped")

