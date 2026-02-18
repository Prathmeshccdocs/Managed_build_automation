"""
ClickUp OAuth2 authentication handler.
"""
import json
import logging
import os
import time
from typing import Dict, Optional
import requests

from Phase_1.settings import Settings

logger = logging.getLogger(__name__)

CLICKUP_OAUTH_BASE = "https://app.clickup.com/api"
TOKEN_ENDPOINT = "https://api.clickup.com/api/v2/oauth/token"


class OAuth2TokenManager:
    """Manages OAuth2 token storage, refresh, and retrieval."""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.token_file = settings.oauth_token_file
        self._cached_token: Optional[Dict] = None
    
    def has_valid_token(self) -> bool:
        """Check if we have a valid OAuth2 token."""
        token_data = self.load_token()
        if not token_data:
            return False
        
        # Check if token exists and is not expired
        expires_at = token_data.get('expires_at', 0)
        return time.time() < expires_at - 300  # 5 min buffer
    
    def load_token(self) -> Optional[Dict]:
        """Load token from file."""
        if self._cached_token:
            return self._cached_token
        
        if not os.path.exists(self.token_file):
            return None
        
        try:
            with open(self.token_file, 'r') as f:
                token_data = json.load(f)
                self._cached_token = token_data
                return token_data
        except Exception as e:
            logger.error(f"Failed to load OAuth token: {e}")
            return None
    
    def save_token(self, token_data: Dict) -> None:
        """Save token to file."""
        try:
            # Add expiration timestamp
            if 'expires_in' in token_data and 'expires_at' not in token_data:
                token_data['expires_at'] = time.time() + token_data['expires_in']
            elif 'expires_at' not in token_data:
                # Default to 1 year if no expiration provided
                token_data['expires_at'] = time.time() + (365 * 24 * 60 * 60)
                logger.warning("No token expiration provided, defaulting to 1 year")
            
            with open(self.token_file, 'w') as f:
                json.dump(token_data, f, indent=2)
            
            self._cached_token = token_data
            logger.info("OAuth token saved successfully")
        except Exception as e:
            logger.error(f"Failed to save OAuth token: {e}")
    
    def get_access_token(self) -> Optional[str]:
        """Get valid access token, refreshing if necessary."""
        token_data = self.load_token()
        
        if not token_data:
            logger.warning("No OAuth token found. Please authorize the application.")
            return None
        
        # Check if token is expired or about to expire
        expires_at = token_data.get('expires_at', 0)
        
        if time.time() >= expires_at - 300:  # 5 min buffer
            logger.info("Access token expired, refreshing...")
            token_data = self.refresh_token(token_data.get('refresh_token'))
            if not token_data:
                return None
        
        return token_data.get('access_token')
    
    def refresh_token(self, refresh_token: str = None) -> Optional[Dict]:
        """Refresh the access token using refresh token."""
        if not refresh_token:
            logger.warning("No refresh token available - ClickUp tokens don't expire, continuing with current token")
            # ClickUp access tokens don't seem to expire or provide refresh tokens
            # Just return the current token
            return self.load_token()
        
        try:
            logger.info("Refreshing OAuth access token...")
            
            payload = {
                'client_id': self.settings.clickup_client_id,
                'client_secret': self.settings.clickup_client_secret,
                'grant_type': 'refresh_token',
                'refresh_token': refresh_token
            }
            
            response = requests.post(
                TOKEN_ENDPOINT,
                json=payload,
                timeout=30
            )
            
            if response.ok:
                token_data = response.json()
                self.save_token(token_data)
                logger.info("Token refreshed successfully")
                return token_data
            else:
                logger.error(f"Token refresh failed: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Error refreshing token: {e}")
            return None
    
    def exchange_code_for_token(self, code: str) -> Optional[Dict]:
        """Exchange authorization code for access token."""
        try:
            logger.info("Exchanging authorization code for token...")
            
            payload = {
                'client_id': self.settings.clickup_client_id,
                'client_secret': self.settings.clickup_client_secret,
                'code': code,
                'grant_type': 'authorization_code'
            }
            
            response = requests.post(
                TOKEN_ENDPOINT,
                json=payload,
                timeout=30
            )
            
            if response.ok:
                token_data = response.json()
                self.save_token(token_data)
                logger.info("Successfully obtained OAuth access token")
                return token_data
            else:
                logger.error(f"Token exchange failed: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Error exchanging code: {e}")
            return None
    
    def get_authorization_url(self) -> str:
        """Generate the OAuth authorization URL."""
        client_id = self.settings.clickup_client_id
        redirect_uri = self.settings.oauth_redirect_uri
        
        auth_url = (
            f"{CLICKUP_OAUTH_BASE}?"
            f"client_id={client_id}&"
            f"redirect_uri={redirect_uri}"
        )
        
        return auth_url
    
    def clear_token(self) -> None:
        """Clear the stored token."""
        if os.path.exists(self.token_file):
            os.remove(self.token_file)
        self._cached_token = None
        logger.info("OAuth token cleared")


def get_oauth_headers(settings: Settings) -> Optional[Dict[str, str]]:
    """
    Get headers with OAuth2 access token.
    Returns None if no valid token is available.
    """
    token_manager = OAuth2TokenManager(settings)
    access_token = token_manager.get_access_token()
    
    if not access_token:
        return None
    
    return {
        "Authorization": access_token,
        "Content-Type": "application/json"
    }

