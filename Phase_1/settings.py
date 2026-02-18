"""
Application settings using Pydantic BaseSettings.
Loads configuration from environment variables and .env file.
"""
import logging
import os
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application configuration settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # Ignore extra fields from .env
    )
    
    # Google Drive Configuration
    google_service_account_json: str = Field(
        default="./managed-cc-build-service.json",
        description="Path to Google service account JSON file"
    )
    drive_root_folder_id: str = Field(
        default="",
        description="Google Drive root folder ID for client folders"
    )
    google_workspace_domain: str = Field(
        default="",
        description="Google Workspace domain"
    )
    
    # Optional Drive sharing
    drive_domain_share: str = Field(
        default="",
        description="Domain to share folders with (empty to skip)"
    )
    drive_domain_role: str = Field(
        default="reader",
        description="Role for domain sharing: reader, commenter, or writer"
    )
    
    # ClickUp Configuration
    use_oauth: bool = Field(
        default=False,
        description="Use OAuth2 instead of API token (true/false)"
    )
    
    clickup_api_token: str = Field(
        default="",
        description="ClickUp API token"
    )
    
    # OAuth2 Configuration
    clickup_client_id: str = Field(
        default="",
        description="ClickUp OAuth2 client ID"
    )
    clickup_client_secret: str = Field(
        default="",
        description="ClickUp OAuth2 client secret"
    )
    oauth_redirect_uri: str = Field(
        default="",
        description="OAuth2 redirect URI (must match ClickUp app settings)"
    )
    oauth_token_file: str = Field(
        default=".clickup_oauth_token.json",
        description="File to store OAuth2 tokens"
    )
    
    use_template_json: bool = Field(
        default=True,
        description="Use local JSON template file instead of fetching from ClickUp (true/false)"
    )
    
    template_json_file: str = Field(
        default="template.json",
        description="Path to JSON template file"
    )
    
    template_list_id: str = Field(
        default="",
        description="ClickUp template list ID to duplicate (used when use_template_json=false)"
    )
    clickup_space_id: str = Field(
        default="",
        description="ClickUp space ID (auto-detected if empty)"
    )
    clickup_folder_id: str = Field(
        default="",
        description="ClickUp folder ID to create lists in (creates new folder if empty)"
    )
    
    # Application Settings
    default_tz: str = Field(
        default="America/New_York",
        description="Default timezone"
    )
    dry_run: bool = Field(
        default=False,
        description="When true, skip external mutations and log intended actions"
    )
    wait_for_duplication: bool = Field(
        default=True,
        description="Poll until list duplication finishes"
    )
    duplication_timeout: int = Field(
        default=60,
        description="Timeout in seconds for list duplication polling"
    )
    duplication_poll_interval: int = Field(
        default=3,
        description="Poll interval in seconds for list duplication"
    )
    
    # API Rate Limiting
    drive_api_delay: float = Field(
        default=0.1,
        description="Minimum delay between Drive API calls (seconds)"
    )
    sheets_api_delay: float = Field(
        default=0.2,
        description="Minimum delay between Sheets API calls (seconds)"
    )
    clickup_api_delay: float = Field(
        default=0.15,
        description="Minimum delay between ClickUp API calls (seconds)"
    )
    
    # Slack Configuration
    slack_bot_token: str = Field(
        default="",
        description="Slack bot token (xoxb-...)"
    )
    slack_user_token: str = Field(
        default="",
        description="Slack user token (xoxp-...) - uses user permissions instead of bot"
    )
    slack_use_admin_api: bool = Field(
        default=True,
        description="Use Slack Admin API for Enterprise Grid (requires admin.conversations:write scope)"
    )
    slack_method: str = Field(
        default="create_channel",
        description="Slack integration method: 'create_channel', 'workflow_webhook', 'default_channel', 'dm', or 'webhook'"
    )
    slack_workflow_webhook_url: str = Field(
        default="",
        description="Slack workflow webhook URL (for method='workflow_webhook') - bypasses bot restrictions"
    )
    slack_default_channel_id: str = Field(
        default="",
        description="Default Slack channel ID (for method='default_channel')"
    )
    slack_webhook_url: str = Field(
        default="",
        description="Slack webhook URL (for method='webhook')"
    )
    
    # Ngrok Configuration
    ngrok_static_domain: str = Field(
        default="",
        description="Static domain for ngrok (e.g., 'your-subdomain.ngrok-free.dev')"
    )
    
    # Email Configuration
    email_sender_address: str = Field(
        default="",
        description="Email address to send from (requires domain-wide delegation)"
    )
    
    # SMS Configuration (optional)
    enable_sms: bool = Field(
        default=False,
        description="Enable SMS sending (true/false)"
    )
    client_phone: str = Field(
        default="",
        description="Client phone number for SMS (optional)"
    )
    
    # Phase 3 - Meeting Scheduling Configuration
    cs_manager_email: str = Field(
        default="",
        description="CS Manager email address for calendar invites (optional)"
    )
    
    # Phase 4 - Onboarding Configuration
    loom_video_url: str = Field(
        default="",
        description="Loom video URL for calendar syncing instructions (optional)"
    )

    # Phase 3 - Availability Sheet
    cs_availability_sheet_id: str = Field(
        default="",
        description="Google Sheet ID for CS Manager availability"
    )
    cs_availability_tab_name: str = Field(
        default="Internal CS Availability",
        description="Tab name in the availability sheet"
    )

    # Phase CRM - Onboarding
    onboarding_form_url: str = Field(
        default="",
        description="URL for the client onboarding form"
    )
    crm_token_file: str = Field(
        default="token.json",
        description="OAuth token file for Gmail API"
    )

    # Phase 2 - Sheet Templates
    data_warehouse_template_id: str = Field(
        default="",
        description="Google Sheet ID for the Data Warehouse template"
    )
    appointment_tracker_template_id: str = Field(
        default="",
        description="Google Sheet ID for the Appointment Tracker template"
    )


def get_settings() -> Settings:
    """Load and return application settings."""
    settings = Settings()
    return settings


def print_startup_config(settings: Settings):
    """Print redacted configuration on startup."""
    logger.info("=" * 60)
    logger.info("Managed CC Build - Phase 0 Webhook Service")
    logger.info("=" * 60)
    logger.info("Configuration:")
    logger.info(f"  Google Service Account: {settings.google_service_account_json}")
    logger.info(f"  Drive Root Folder ID: {settings.drive_root_folder_id}")
    logger.info(f"  Workspace Domain: {settings.google_workspace_domain}")
    
    if settings.drive_domain_share:
        logger.info(f"  Domain Share: {settings.drive_domain_share} ({settings.drive_domain_role})")
    else:
        logger.info("  Domain Share: Disabled")
    
    # Show authentication method
    if settings.use_oauth:
        client_id_display = f"{settings.clickup_client_id[:8]}..." if len(settings.clickup_client_id) > 8 else "[NOT SET]"
        logger.info(f"  Auth Method: OAuth2 (USE_OAUTH=true)")
        logger.info(f"  Client ID: {client_id_display}")
        logger.info(f"  OAuth Status: Check http://localhost:8000/oauth/status")
    else:
        token_display = f"{settings.clickup_api_token[:8]}..." if len(settings.clickup_api_token) > 8 else "[NOT SET]"
        logger.info(f"  Auth Method: API Token (USE_OAUTH=false)")
        logger.info(f"  API Token: {token_display}")
    
    # Show template source
    if settings.use_template_json:
        logger.info(f"  Template Source: JSON File (USE_TEMPLATE_JSON=true)")
        logger.info(f"  Template File: {settings.template_json_file}")
    else:
        logger.info(f"  Template Source: ClickUp API (USE_TEMPLATE_JSON=false)")
        logger.info(f"  Template List ID: {settings.template_list_id}")
    
    if settings.clickup_space_id:
        logger.info(f"  Space ID (Override): {settings.clickup_space_id}")
    else:
        logger.info("  Space ID: Auto-detect from template list")
    
    if settings.clickup_folder_id:
        logger.info(f"  Folder ID (Fixed): {settings.clickup_folder_id}")
        logger.info("  Mode: Create lists in existing folder")
    else:
        logger.info("  Folder ID: Create new folder for each client")
        logger.info("  Mode: Create folder + list")
    
    logger.info(f"  Default Timezone: {settings.default_tz}")
    logger.info(f"  DRY RUN Mode: {settings.dry_run}")
    logger.info(f"  Wait for Duplication: {settings.wait_for_duplication}")
    
    if settings.wait_for_duplication:
        logger.info(f"  Duplication Timeout: {settings.duplication_timeout}s")
        logger.info(f"  Poll Interval: {settings.duplication_poll_interval}s")
    
    logger.info("")
    logger.info("API Rate Limiting:")
    logger.info(f"  Drive API Delay: {settings.drive_api_delay}s")
    logger.info(f"  Sheets API Delay: {settings.sheets_api_delay}s")
    logger.info(f"  ClickUp API Delay: {settings.clickup_api_delay}s")
    
    logger.info("=" * 60)
    
    # Validate service account file exists
    if not os.path.exists(settings.google_service_account_json):
        logger.warning(f"WARNING: Service account file not found: {settings.google_service_account_json}")
    
    if not settings.clickup_api_token or settings.clickup_api_token == "your_clickup_api_token_here":
        logger.warning("WARNING: ClickUp API token not configured")

