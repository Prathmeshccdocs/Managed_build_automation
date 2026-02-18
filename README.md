# Managed CC Build - Automation Workflow

This project automates the client onboarding process for CCDocs. It orchestrates a multi-phase workflow triggered by GoHighLevel (GHL) form submissions, interacting with Google Drive, ClickUp, Slack, Gmail, and Google Calendar.

## 🚀 System Architecture

The system is divided into two distinct workflows triggered by separate webhooks:

### 1️⃣ Main Workflow (Phase 1, 2 & CRM)
**Trigger**: Submission of the initial GHL "Main" Form (Contract/Invoice).
**Endpoint**: `/webhooks/ghl/form`

*   **Phase 1: Core Infrastructure**
    *   **Normalization**: Standardizes GHL webhook payload data.
    *   **Google Drive**: Creates a client-specific folder and configures domain permissions.
    *   **ClickUp**: creates a new folder/list from a template for the client.
    *   **File Management**: Downloads signed contracts and invoices from GHL and uploads them to the new Drive folder. Links these files to specific ClickUp tasks.

*   **Phase 2: Workspace Setup**
    *   **ClickUp Task**: Creates a tracking task in the master "Client List".
    *   **Slack Integration**: Creates a private channel (e.g., `#client-company-admin`), adds team members, and posts a welcome message.
        *   *Supports both Slack Admin API (Enterprise) and Workflow Webhooks.*
    *   **Sheet Duplication**: (Currently Disabled) Intended to duplicate "Data Warehouse" and "Appointment Tracker" sheets.

*   **Phase CRM: Communications**
    *   **Onboarding Email**: Sends a branded welcome email to the client using the Gmail API. This email contains the link to the **Onboarding Form**.

### 2️⃣ Scheduling Workflow (Phase 3)
**Trigger**: Submission of the GHL "Onboarding" Form (sent in Phase CRM).
**Endpoint**: `/webhooks/ghl/onboarding-form`

*   **Phase 3: Meeting Scheduler**
    *   **Parsing**: Extracts preferred meeting time slots (Day/Time) from the form.
    *   **Availability Check**: Reads "Internal CS Availability" from a central Google Sheet to find a matching Client Success Manager (CSM).
    *   **Calendar Scheduling**: Uses the Google Calendar API to book a **recurring weekly meeting** (60 mins) between the client and the matched CSM.
    *   **Assignment Tracking**: Updates the CSM's assigned meeting count in the availability sheet to ensure balanced distribution.

---

## 🛠️ Setup & Configuration

### 1. Prerequisites
*   **Python**: 3.10+
*   **ngrok**: For exposing local webhooks.
*   **Google Cloud Project**: Service Account with enabled APIs (Drive, Sheets, Calendar, Gmail).
*   **ClickUp API**: API Token or OAuth application.
*   **Slack App**: Bot User OAuth Token or Workflow Webhook URL.

### 2. Environment Variables (`.env`)
Copy `.env.example` to `.env` and configure:
*   **Google**: `GOOGLE_SERVICE_ACCOUNT_JSON`, `DRIVE_ROOT_FOLDER_ID`, `GOOGLE_WORKSPACE_DOMAIN`.
*   **ClickUp**: `CLICKUP_API_TOKEN`, `TEMPLATE_LIST_ID`, `CLICKUP_SPACE_ID`.
*   **Slack**: `SLACK_BOT_TOKEN`, `SLACK_USER_TOKEN`, `SLACK_WORKFLOW_WEBHOOK_URL`.
*   **Phase 3**: `CS_AVAILABILITY_SHEET_ID`.
*   **Ngrok**: `NGROK_STATIC_DOMAIN`.

### 3. Configuration Files
*   **`Phase_2/slack_config.json`**: Map internal team roles to Slack User IDs.
    *   *Usage*: Used to invite specific teams (HR, CS, etc.) to new client channels.
*   **`Phase_3/cs_manager_config.json`**: Define CS Managers and their calendar IDs.
    *   *Usage*: Used to map CSM names to their Google Calendar emails for scheduling.

---

## 🏃 Running the Service

The project uses `uvicorn` to run a FastAPI server, wrapped in a helper script that manages `ngrok` automatically.

1.  **Start the Service**:
    ```bash
    python run_webhook.py
    ```
    *   This starts the FastAPI server on port 8000.
    *   Launches ngrok to create a public tunnel (using `NGROK_STATIC_DOMAIN` if configured).
    *   Prints the public Webhook URLs to the console.

2.  **Configure GoHighLevel**:
    *   Point the **Main Form** webhook to: `https://<your-domain>/webhooks/ghl/form`
    *   Point the **Onboarding Form** webhook to: `https://<your-domain>/webhooks/ghl/onboarding-form`

---

## � Directory Structure

*   **`Phase_1/`**: Core logic (Drive, ClickUp, Normalization).
*   **`Phase_2/`**: Workspace logic (Slack, ClickUp Client Task).
    *   `slack_config.json`: User ID mappings.
*   **`Phase_3/`**: Scheduling logic (Availability, Calendar).
    *   `cs_manager_config.json`: CSM details.
    *   `availability.py`: Google Sheets interaction.
*   **`phase_crm/`**: Email notifications.
    *   `email.py`: Gmail API handler.
*   **`tests/`**: Unit tests.
*   **`logs/`**: Application logs (ignored by git).
*   **`webhook_test_captures/`**: Saved JSON payloads from incoming webhooks (for debugging).

---

## � Security Notes
*   **Secrets**: All API keys and tokens are in `.env` (not committed).
*   **Service Accounts**: JSON key files are ignored by `.gitignore`.
*   **Validation**: The system verifies signatures and payload integrity where possible.

---

## 📜 License
MIT License
