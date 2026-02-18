#!/usr/bin/env python3
"""Run webhook service - comprehensive with diagnostics."""
import subprocess
import sys
import time
import requests
import os
import json

def print_header(text):
    """Print section header."""
    print()
    print("=" * 80)
    print(f"  {text}")
    print("=" * 80)
    print()

def kill_processes():
    """Kill existing processes."""
    try:
        subprocess.run(["taskkill", "/F", "/IM", "ngrok.exe"], 
                       capture_output=True, timeout=2)
    except:
        pass

def check_ngrok():
    """Check if ngrok is installed and accessible."""
    try:
        result = subprocess.run(["ngrok", "version"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            version = result.stdout.strip()
            print(f"[OK] ngrok found: {version}")
            return True
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    
    print()
    print("=" * 80)
    print("ERROR: ngrok is required but not found!")
    print("=" * 80)
    print()
    print("This webhook service REQUIRES ngrok for external access.")
    print()
    print("Installation:")
    print("  1. Download: https://ngrok.com/download")
    print("  2. Or install via: winget install ngrok.ngrok")
    print()
    print("Configuration:")
    print("  1. Get authtoken: https://dashboard.ngrok.com/get-started/your-authtoken")
    print("  2. Run: ngrok config add-authtoken YOUR_TOKEN")
    print()
    print("Then restart this script.")
    print("=" * 80)
    sys.exit(1)

print_header("Managed CC Build - Webhook Service")

# Check ngrok first
check_ngrok()

# Configuration
USE_STATIC_DOMAIN = True  # Set to False to use dynamic domain
STATIC_DOMAIN = "unrotary-cutcha-bari.ngrok-free.dev"

print("Cleaning up...")
kill_processes()
time.sleep(2)

print_header("STEP 1: Start Server")

# Always start fresh server
print("Starting fresh server...")
print("Opening server in new window...")
print("IMPORTANT: Watch the 'Webhook Server - WATCH FOR LOGS' window for all logs!")
print()

# Start server in new window
if os.name == 'nt':
    subprocess.Popen(
        f'start "Webhook Server - WATCH FOR LOGS" cmd /k "cd /d {os.getcwd()} && {sys.executable} -m uvicorn Phase_1.main:app --reload --port 8000"',
        shell=True
    )

# Wait for startup
print("Waiting for server to start (15-20 seconds with --reload)...")
server_running = False
for i in range(30):
    try:
        response = requests.get("http://localhost:8000/healthz", timeout=2)
        if response.ok:
            print(f"\n[OK] Server is running")
            server_running = True
            break
    except:
        time.sleep(1)
        if i % 5 == 0 and i > 0:
            print(f"  {i}s...", end="", flush=True)

if not server_running:
    print("\n[ERROR] Server failed to start")
    print("        Check the 'Webhook Server' window for errors")
    sys.exit(1)

print_header("STEP 2: Test Local Webhook")

# COMMENTED OUT: Automatic webhook test to avoid triggering background processing
# print("Testing instant endpoint first...")
# try:
#     response = requests.post("http://localhost:8000/test-instant", timeout=2)
#     if response.ok:
#         print("[OK] Server responds instantly")
#     else:
#         print(f"[WARNING] Instant test returned {response.status_code}")
# except Exception as e:
#     print(f"[ERROR] Server not responding: {e}")
#     sys.exit(1)

# print()
# print("Testing webhook endpoint...")
# test_payload = {"full_name": "Test", "email": "test@test.com"}

# try:
#     start_time = time.time()
#     response = requests.post(
#         "http://localhost:8000/webhooks/ghl/form",
#         json=test_payload,
#         timeout=3
#     )
#     elapsed = time.time() - start_time
#     
#     print(f"Response time: {elapsed:.3f}s")
#     print(f"Status: {response.status_code}")
#     
#     if response.ok:
#         print("[OK] Local webhook is working")
#         if elapsed < 1.0:
#             print(f"[OK] Response time is fast enough ({elapsed:.3f}s < 1.0s)")
#         else:
#             print(f"[WARNING] Response time is slow ({elapsed:.3f}s)")
#     else:
#         print(f"[ERROR] Webhook returned {response.status_code}")
#         print(f"        Response: {response.text[:200]}")
# except Exception as e:
#     print(f"[ERROR] Local webhook test failed: {e}")
#     print("        Check the 'Webhook Server' window for errors")
#     sys.exit(1)

print("[SKIPPED] Webhook test - will only trigger on actual form submission")

print_header("STEP 3: Start ngrok")

# Start ngrok
if USE_STATIC_DOMAIN:
    print(f"Starting ngrok with static domain: {STATIC_DOMAIN}")
    webhook_url = f"https://{STATIC_DOMAIN}/webhooks/ghl/form"
    ngrok_cmd = ["ngrok", "http", "8000", "--domain", STATIC_DOMAIN, "--host-header=rewrite"]
else:
    print("Starting ngrok with dynamic domain...")
    webhook_url = None
    ngrok_cmd = ["ngrok", "http", "8000", "--host-header=rewrite"]

ngrok_process = subprocess.Popen(ngrok_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

print("Waiting for ngrok tunnel to establish...")
time.sleep(8)

# Verify ngrok tunnel
ngrok_ok = False
for i in range(15):
    try:
        response = requests.get("http://localhost:4040/api/tunnels", timeout=2)
        if response.ok:
            data = response.json()
            tunnels = data.get("tunnels", [])
            
            if tunnels:
                tunnel = tunnels[0]
                public_url = tunnel.get("public_url", "")
                
                if not USE_STATIC_DOMAIN or STATIC_DOMAIN in public_url:
                    webhook_url = f"{public_url}/webhooks/ghl/form"
                    ngrok_ok = True
                    print(f"[OK] ngrok tunnel active: {public_url}")
                    break
    except:
        pass
    time.sleep(1)

if not ngrok_ok:
    print()
    print("=" * 80)
    print("ERROR: ngrok tunnel failed to establish!")
    print("=" * 80)
    print()
    print("Possible causes:")
    print("  1. ngrok authtoken not configured properly")
    print("  2. Static domain not available or not authorized")
    print("  3. Network connectivity issues")
    print("  4. ngrok version too old (update with: ngrok update)")
    print()
    print("Quick fix:")
    print("  ngrok config add-authtoken YOUR_TOKEN")
    print("  ngrok update")
    print()
    print("Then restart this script.")
    print("=" * 80)
    
    # Cleanup
    if ngrok_process:
        ngrok_process.terminate()
    kill_processes()
    sys.exit(1)

print_header("STEP 4: Webhook Ready")

print(f"Webhook URL: {webhook_url}")
print()
print("[INFO] Automatic webhook test DISABLED to prevent triggering automation")
print("[INFO] The webhook is ready and waiting for real GHL form submissions")
print()
print("To manually test the webhook (without triggering full automation):")
print("  Visit: http://localhost:4040")
print("  Use the 'Replay' feature in ngrok dashboard")
print()
print("Or use curl:")
print(f'  curl -X POST {webhook_url} \\')
print('    -H "Content-Type: application/json" \\')
print('    -d \'{"full_name": "Test User", "email": "test@example.com"}\'')

# COMMENTED OUT: Automatic webhook test to prevent triggering the automation on startup
# This was causing the full workflow to run immediately when starting the server
# 
# test_payload = {"full_name": "Test", "email": "test@test.com"}
# try:
#     start_time = time.time()
#     response = requests.post(
#         webhook_url,
#         json=test_payload,
#         timeout=10,
#         headers={"ngrok-skip-browser-warning": "true"}
#     )
#     elapsed = time.time() - start_time
#     
#     print(f"Response time: {elapsed:.3f}s")
#     print(f"Status: {response.status_code}")
#     
#     if response.ok:
#         print("[OK] Webhook is responding!")
#         data = response.json()
#         print(f"Response: {json.dumps(data, indent=2)}")
#     else:
#         print(f"[WARNING] Webhook returned {response.status_code}")
#         print(f"Response (first 500 chars): {response.text[:500]}")
# except Exception as e:
#     print(f"[WARNING] Could not test webhook: {e}")

print_header("SUCCESS - WEBHOOK SERVICE READY!")

print("YOUR WEBHOOK URL FOR GOHIGHLEVEL:")
print()
print(f"   {webhook_url}")
print()
print("=" * 80)
print()
print("WEBHOOK LOGS:")
print("  - Check the 'Webhook Server - WATCH FOR LOGS' window")
print("  - All requests and processing steps appear there")
print()
print("NGROK DASHBOARD:")
print("  - URL: http://localhost:4040")
print("  - Shows all incoming requests in real-time")
print()
print("READY FOR GOHIGHLEVEL:")
print("  1. Configure GHL webhook with URL above")
print("  2. Submit your GHL form")
print("  3. Watch the server window for processing logs")
print("  4. Check ClickUp for duplicated list")
print("  5. Check Google Drive for new folder")
print("  6. Check Google Sheets for duplicated templates")
print()
print("ENDPOINTS:")
print(f"  - Main Form: {webhook_url}")
print(f"  - Onboarding: https://{STATIC_DOMAIN}/webhooks/ghl/onboarding-form")
print()
print("=" * 80)
print()
print("Press Ctrl+C to stop...")

# Keep running
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\n\nStopping...")
    if ngrok_process:
        ngrok_process.terminate()
    kill_processes()
    print("Stopped.")
