"""
Google Drive operations for creating and managing client folders.
"""
import logging
import os
import requests
from typing import Dict, Optional
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseUpload
from io import BytesIO

from Phase_1.settings import Settings
from Phase_1.rate_limiter import rate_limit_drive, with_retry

logger = logging.getLogger(__name__)

# Google Drive API scopes
SCOPES = ['https://www.googleapis.com/auth/drive']


def get_drive_service(settings: Settings):
    """
    Create and return Google Drive API service.
    
    Args:
        settings: Application settings
        
    Returns:
        Google Drive API service instance
    """
    if settings.dry_run:
        logger.info("[DRY RUN] Would initialize Google Drive service")
        return None
    
    if not os.path.exists(settings.google_service_account_json):
        raise FileNotFoundError(
            f"Service account file not found: {settings.google_service_account_json}"
        )
    
    logger.debug(f"Loading service account from: {settings.google_service_account_json}")
    
    credentials = service_account.Credentials.from_service_account_file(
        settings.google_service_account_json,
        scopes=SCOPES
    )
    
    # Build service with credentials only (http parameter is deprecated)
    service = build('drive', 'v3', credentials=credentials)
    logger.debug("Google Drive service initialized")
    
    return service


@with_retry(max_retries=3, retry_delay=2.0)
@rate_limit_drive
def create_client_folder(title: str, settings: Settings) -> Dict[str, str]:
    """
    Create a new client folder in Google Drive.
    
    Args:
        title: Folder name/title
        settings: Application settings
        
    Returns:
        Dictionary with "id" and "webViewLink" of created folder
    """
    print(f"Creating Google Drive folder: {title}", flush=True)
    logger.info(f"Creating client folder: {title}")
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would create folder '{title}' under parent {settings.drive_root_folder_id}")
        return {
            "id": "DRY_RUN_FOLDER_ID_123",
            "webViewLink": f"https://drive.google.com/drive/folders/DRY_RUN_FOLDER_ID_123"
        }
    
    try:
        service = get_drive_service(settings)
        
        file_metadata = {
            'name': title,
            'mimeType': 'application/vnd.google-apps.folder',
            'parents': [settings.drive_root_folder_id]
        }
        
        logger.debug(f"Creating folder with metadata: {file_metadata}")
        
        # Use supportsAllDrives=True to support Shared Drives
        folder = service.files().create(
            body=file_metadata,
            fields='id, webViewLink',
            supportsAllDrives=True
        ).execute()
        
        folder_id = folder.get('id')
        web_view_link = folder.get('webViewLink')
        
        print(f"Drive folder created: {folder_id}", flush=True)
        logger.info(f"Folder created successfully: {folder_id}")
        logger.debug(f"Folder link: {web_view_link}")
        
        return {
            "id": folder_id,
            "webViewLink": web_view_link
        }
        
    except HttpError as e:
        logger.error(f"Error creating folder: {e}")
        raise Exception(f"Failed to create Google Drive folder: {e}")
    except Exception as e:
        logger.error(f"Unexpected error creating folder: {e}")
        raise


@with_retry(max_retries=3, retry_delay=2.0)
@rate_limit_drive
def maybe_add_domain_permission(file_id: str, settings: Settings) -> None:
    """
    Add domain-wide permission to a folder if configured.
    
    Args:
        file_id: Google Drive file/folder ID
        settings: Application settings
    """
    if not settings.drive_domain_share:
        logger.debug("Domain sharing not configured, skipping")
        return
    
    logger.info(f"Adding domain permission: {settings.drive_domain_share} ({settings.drive_domain_role})")
    
    if settings.dry_run:
        logger.info(
            f"[DRY RUN] Would add permission: type=domain, "
            f"domain={settings.drive_domain_share}, "
            f"role={settings.drive_domain_role}, "
            f"allowFileDiscovery=True"
        )
        return
    
    try:
        service = get_drive_service(settings)
        
        permission = {
            'type': 'domain',
            'domain': settings.drive_domain_share,
            'role': settings.drive_domain_role,
            'allowFileDiscovery': True
        }
        
        logger.debug(f"Creating permission: {permission}")
        
        service.permissions().create(
            fileId=file_id,
            body=permission,
            fields='id',
            supportsAllDrives=True
        ).execute()
        
        logger.info(f"Domain permission added successfully to {file_id}")
        
    except HttpError as e:
        logger.error(f"Error adding domain permission: {e}")
        raise Exception(f"Failed to add domain permission: {e}")
    except Exception as e:
        logger.error(f"Unexpected error adding permission: {e}")
        raise


@with_retry(max_retries=3, retry_delay=2.0)
@rate_limit_drive
def upload_file_to_drive(
    file_url: str,
    file_name: str,
    folder_id: str,
    settings: Settings
) -> Optional[Dict[str, str]]:
    """
    Download a file from URL and upload it to Google Drive.
    
    Args:
        file_url: URL to download file from
        file_name: Name for the file in Drive
        folder_id: Google Drive folder ID to upload to
        settings: Application settings
        
    Returns:
        Dictionary with "id" and "webViewLink" of uploaded file, or None if failed
    """
    logger.info(f"Uploading file to Drive: {file_name}")
    print(f"Uploading file to Drive: {file_name}", flush=True)
    
    if settings.dry_run:
        logger.info(f"[DRY RUN] Would upload '{file_name}' to folder {folder_id}")
        return {
            "id": "DRY_RUN_FILE_ID_123",
            "webViewLink": f"https://drive.google.com/file/d/DRY_RUN_FILE_ID_123/view"
        }
    
    try:
        # Download file from URL
        print(f"  Downloading from: {file_url}", flush=True)
        response = requests.get(file_url, timeout=30)
        
        if response.status_code != 200:
            logger.error(f"Failed to download file: HTTP {response.status_code}")
            print(f"  ERROR: Failed to download file (HTTP {response.status_code})", flush=True)
            return None
        
        file_content = response.content
        file_size_mb = len(file_content) / (1024 * 1024)
        print(f"  Downloaded: {file_size_mb:.2f} MB", flush=True)
        
        # AUTO-DETECT ACTUAL FILE TYPE from file magic bytes (100% reliable)
        # This reads the file signature from the actual binary content
        detected_ext = None
        detected_mime = None
        
        if len(file_content) >= 4:
            # Read first 4 bytes (magic bytes)
            magic_bytes = file_content[:4]
            
            # PNG: 89 50 4E 47 (‰PNG)
            if magic_bytes[:4] == b'\x89\x50\x4E\x47':
                detected_ext = '.png'
                detected_mime = 'image/png'
                logger.info("Detected file type: PNG (from magic bytes)")
                print(f"  DETECTED: PNG image (from file signature)", flush=True)
            
            # JPEG: FF D8 FF
            elif magic_bytes[:3] == b'\xFF\xD8\xFF':
                detected_ext = '.jpg'
                detected_mime = 'image/jpeg'
                logger.info("Detected file type: JPEG (from magic bytes)")
                print(f"  DETECTED: JPEG image (from file signature)", flush=True)
            
            # PDF: 25 50 44 46 (%PDF)
            elif magic_bytes[:4] == b'\x25\x50\x44\x46':
                detected_ext = '.pdf'
                detected_mime = 'application/pdf'
                logger.info("Detected file type: PDF (from magic bytes)")
                print(f"  DETECTED: PDF document (from file signature)", flush=True)
            
            # GIF: 47 49 46 38 (GIF8)
            elif magic_bytes[:4] == b'\x47\x49\x46\x38':
                detected_ext = '.gif'
                detected_mime = 'image/gif'
                logger.info("Detected file type: GIF (from magic bytes)")
                print(f"  DETECTED: GIF image (from file signature)", flush=True)
            
            else:
                # Fallback: Try Content-Type header
                content_type = response.headers.get('Content-Type', '').lower()
                logger.info(f"Could not detect from magic bytes, using Content-Type: {content_type}")
                
                content_type_to_ext = {
                    'image/png': ('.png', 'image/png'),
                    'image/jpeg': ('.jpg', 'image/jpeg'),
                    'image/jpg': ('.jpg', 'image/jpeg'),
                    'image/gif': ('.gif', 'image/gif'),
                    'application/pdf': ('.pdf', 'application/pdf'),
                    'text/plain': ('.txt', 'text/plain'),
                }
                
                for ct, (ext, mime) in content_type_to_ext.items():
                    if ct in content_type:
                        detected_ext = ext
                        detected_mime = mime
                        break
        
        # AUTO-CORRECT filename if we detected a different extension
        current_ext = os.path.splitext(file_name)[1].lower()
        if detected_ext and detected_ext != current_ext:
            base_name = os.path.splitext(file_name)[0]
            file_name = f"{base_name}{detected_ext}"
            logger.info(f"AUTO-CORRECTED: {current_ext} -> {detected_ext}")
            print(f"  [AUTO-CORRECT] File extension changed from {current_ext} to {detected_ext}", flush=True)
            print(f"  [FINAL] Filename: {file_name}", flush=True)
        
        # Upload to Google Drive
        service = get_drive_service(settings)
        
        # Use detected MIME type if available, otherwise map from extension
        if detected_mime:
            mime_type = detected_mime
            logger.info(f"Using detected MIME type: {mime_type}")
        else:
            # Fallback: Determine MIME type from file extension
            file_ext = os.path.splitext(file_name)[1].lower()
            mime_type_map = {
                '.pdf': 'application/pdf',
                '.png': 'image/png',
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.gif': 'image/gif',
                '.txt': 'text/plain',
                '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            }
            mime_type = mime_type_map.get(file_ext, 'application/octet-stream')
            logger.info(f"Using MIME type from extension: {mime_type}")
        
        file_metadata = {
            'name': file_name,
            'parents': [folder_id]
        }
        
        media = MediaIoBaseUpload(
            BytesIO(file_content),
            mimetype=mime_type,
            resumable=True
        )
        
        logger.debug(f"Uploading file with metadata: {file_metadata}")
        print(f"  Uploading to Drive folder...", flush=True)
        
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id, webViewLink',
            supportsAllDrives=True
        ).execute()
        
        file_id = file.get('id')
        web_view_link = file.get('webViewLink')
        
        print(f"  SUCCESS: File uploaded to Drive", flush=True)
        print(f"  File ID: {file_id}", flush=True)
        print(f"  Link: {web_view_link}", flush=True)
        logger.info(f"File uploaded successfully: {file_id}")
        
        return {
            "id": file_id,
            "webViewLink": web_view_link
        }
        
    except HttpError as e:
        logger.error(f"Error uploading file to Drive: {e}")
        print(f"  ERROR: Failed to upload to Drive: {e}", flush=True)
        return None
    except Exception as e:
        logger.error(f"Unexpected error uploading file: {e}", exc_info=True)
        print(f"  ERROR: {e}", flush=True)
        return None

