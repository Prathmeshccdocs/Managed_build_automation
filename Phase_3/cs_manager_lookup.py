"""
CS Manager lookup and configuration.

Handles mapping CS Manager names from availability sheet to their calendar IDs.
Supports flexible name matching.
"""
import json
import logging
import os
from typing import Optional, Dict, List
from difflib import SequenceMatcher

logger = logging.getLogger(__name__)

# Default config file path
DEFAULT_CONFIG_FILE = os.path.join(os.path.dirname(__file__), 'cs_manager_config.json')


class CSManagerLookup:
    """
    Lookup CS Manager information from configuration file.
    
    Supports:
    - Exact name matching
    - Case-insensitive matching
    - Partial/fuzzy matching
    - Alternate name aliases
    """
    
    def __init__(self, config_file: str = None):
        """
        Initialize CS Manager lookup.
        
        Args:
            config_file: Path to CS Manager config JSON file
        """
        self.config_file = config_file or DEFAULT_CONFIG_FILE
        self.cs_managers: List[Dict] = []
        self.admin_config: Dict = {}
        self._load_config()
    
    def _load_config(self):
        """Load CS Manager configuration from JSON file."""
        try:
            if not os.path.exists(self.config_file):
                logger.warning(f"CS Manager config file not found: {self.config_file}")
                logger.warning("Please create cs_manager_config.json with CS Manager mappings")
                return
            
            with open(self.config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            self.cs_managers = config.get('cs_managers', [])
            self.admin_config = config.get('admin_notification', {})
            
            logger.info(f"Loaded {len(self.cs_managers)} CS Managers from config")
            for manager in self.cs_managers:
                logger.debug(f"  - {manager.get('name')} ({manager.get('email')})")
        
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in config file: {e}")
        except Exception as e:
            logger.error(f"Error loading CS Manager config: {e}")
    
    def _normalize_name(self, name: str) -> str:
        """
        Normalize name for comparison.
        
        - Lowercase
        - Remove extra whitespace
        - Remove punctuation
        """
        import re
        name = name.lower().strip()
        name = re.sub(r'[^\w\s]', '', name)  # Remove punctuation
        name = re.sub(r'\s+', ' ', name)  # Collapse whitespace
        return name
    
    def _similarity_score(self, name1: str, name2: str) -> float:
        """
        Calculate similarity score between two names (0.0 to 1.0).
        
        Uses SequenceMatcher for fuzzy string matching.
        """
        return SequenceMatcher(None, name1, name2).ratio()
    
    def find_manager(self, name: str, similarity_threshold: float = 0.7) -> Optional[Dict]:
        """
        Find CS Manager by name with flexible matching.
        
        Matching strategy:
        1. Exact match (case-insensitive)
        2. Alternate names match
        3. Partial/fuzzy match (if similarity > threshold)
        
        Args:
            name: CS Manager name from availability sheet
            similarity_threshold: Minimum similarity score for fuzzy matching (0.0-1.0)
        
        Returns:
            CS Manager info dict or None if not found
        """
        if not name or not self.cs_managers:
            return None
        
        normalized_input = self._normalize_name(name)
        
        # Strategy 1: Exact match
        for manager in self.cs_managers:
            normalized_manager_name = self._normalize_name(manager.get('name', ''))
            if normalized_input == normalized_manager_name:
                logger.debug(f"Exact match: '{name}' -> {manager.get('name')}")
                return manager
        
        # Strategy 2: Alternate names match
        for manager in self.cs_managers:
            alternate_names = manager.get('alternate_names', [])
            for alt_name in alternate_names:
                normalized_alt = self._normalize_name(alt_name)
                if normalized_input == normalized_alt:
                    logger.debug(f"Alternate name match: '{name}' -> {manager.get('name')} (via '{alt_name}')")
                    return manager
        
        # Strategy 3: Fuzzy match
        best_match = None
        best_score = 0.0
        
        for manager in self.cs_managers:
            # Check primary name
            normalized_manager_name = self._normalize_name(manager.get('name', ''))
            score = self._similarity_score(normalized_input, normalized_manager_name)
            
            if score > best_score:
                best_score = score
                best_match = manager
            
            # Check alternate names
            alternate_names = manager.get('alternate_names', [])
            for alt_name in alternate_names:
                normalized_alt = self._normalize_name(alt_name)
                score = self._similarity_score(normalized_input, normalized_alt)
                
                if score > best_score:
                    best_score = score
                    best_match = manager
        
        if best_match and best_score >= similarity_threshold:
            logger.debug(f"Fuzzy match: '{name}' -> {best_match.get('name')} (score: {best_score:.2f})")
            return best_match
        
        logger.warning(f"No match found for CS Manager: '{name}'")
        return None
    
    def get_calendar_id(self, name: str) -> Optional[str]:
        """
        Get calendar ID for a CS Manager by name.
        
        Args:
            name: CS Manager name
        
        Returns:
            Calendar ID or None if not found
        """
        manager = self.find_manager(name)
        if manager:
            return manager.get('calendar_id')
        return None
    
    def get_email(self, name: str) -> Optional[str]:
        """
        Get email address for a CS Manager by name.
        
        For personal calendars, email = calendar_id.
        
        Args:
            name: CS Manager name
        
        Returns:
            Email address or None if not found
        """
        manager = self.find_manager(name)
        if manager:
            # For personal calendars, calendar_id is the email address
            return manager.get('calendar_id')
        return None
    
    def get_manager_info(self, name: str) -> Optional[Dict]:
        """
        Get full CS Manager info by name.
        
        Args:
            name: CS Manager name
        
        Returns:
            Dict with 'name', 'email', 'calendar_id' or None if not found
        """
        return self.find_manager(name)
    
    def get_admin_email(self) -> Optional[str]:
        """Get admin email for notifications."""
        return self.admin_config.get('admin_email')
    
    def is_admin_notification_enabled(self) -> bool:
        """Check if admin notifications are enabled."""
        return self.admin_config.get('enabled', False)


# Global instance (lazy-loaded)
_lookup_instance: Optional[CSManagerLookup] = None


def get_cs_manager_lookup(config_file: str = None) -> CSManagerLookup:
    """
    Get global CS Manager lookup instance.
    
    Args:
        config_file: Optional path to config file
    
    Returns:
        CSManagerLookup instance
    """
    global _lookup_instance
    
    if _lookup_instance is None or config_file is not None:
        _lookup_instance = CSManagerLookup(config_file)
    
    return _lookup_instance

