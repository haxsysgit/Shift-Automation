"""
Configuration Loader
---------------------
Loads and validates configuration from YAML file.
"""

import yaml
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Config:
    """
    Configuration settings for the Shift Reply Automation System.
    
    All settings are loaded from config/config.yaml.
    """
    # Shift selection preferences
    preferred_locations: list[str] = field(default_factory=list)
    allowed_roles: list[str] = field(default_factory=lambda: ["SC", "CA", "BC"])
    earliest_start: str = "06:00"
    latest_end: str = "19:00"
    min_days: int = 1
    
    # Behavior
    auto_reply: bool = True
    dry_run: bool = True
    
    # Gmail credentials (for IMAP/SMTP)
    gmail_user: str = ""
    gmail_app_password: str = ""
    
    # User details
    user_name: str = "Arinze"
    recipient_name: str = "Shawkat"
    
    # Logging
    log_level: str = "INFO"
    log_to_file: bool = True
    log_file: str = "logs/shift_automation.log"


def load_config(config_path: Optional[str] = None) -> Config:
    """
    Load configuration from YAML file.
    
    Args:
        config_path: Path to config file. Defaults to config/config.yaml
    
    Returns:
        Config object with loaded settings
    """
    if config_path is None:
        # Default to config directory relative to this file
        config_dir = Path(__file__).parent
        config_path = config_dir / "config.yaml"
    
    config_path = Path(config_path)
    
    # Load default config if file doesn't exist
    if not config_path.exists():
        print(f"[WARNING] Config file not found at {config_path}, using defaults")
        return Config()
    
    # Load YAML file
    with open(config_path, "r") as f:
        data = yaml.safe_load(f) or {}
    
    # Create Config object from loaded data
    return Config(
        preferred_locations=data.get("preferred_locations", []),
        allowed_roles=data.get("allowed_roles", ["SC", "CA", "BC"]),
        earliest_start=data.get("earliest_start", "06:00"),
        latest_end=data.get("latest_end", "19:00"),
        min_days=data.get("min_days", 1),
        auto_reply=data.get("auto_reply", True),
        dry_run=data.get("dry_run", True),
        gmail_user=data.get("GMAIL_USER", ""),
        gmail_app_password=data.get("GMAIL_APP_PASSWORD", ""),
        user_name=data.get("user_name", "Arinze"),
        recipient_name=data.get("recipient_name", "Shawkat"),
        log_level=data.get("log_level", "INFO"),
        log_to_file=data.get("log_to_file", True),
        log_file=data.get("log_file", "logs/shift_automation.log")
    )


def save_config(config: Config, config_path: Optional[str] = None) -> None:
    """
    Save configuration to YAML file.
    
    Args:
        config: Config object to save
        config_path: Path to save to. Defaults to config/config.yaml
    """
    if config_path is None:
        config_dir = Path(__file__).parent
        config_path = config_dir / "config.yaml"
    
    config_path = Path(config_path)
    
    # Convert Config to dictionary
    data = {
        "preferred_locations": config.preferred_locations,
        "allowed_roles": config.allowed_roles,
        "earliest_start": config.earliest_start,
        "latest_end": config.latest_end,
        "min_days": config.min_days,
        "auto_reply": config.auto_reply,
        "dry_run": config.dry_run,
        "user_name": config.user_name,
        "recipient_name": config.recipient_name,
        "log_level": config.log_level,
        "log_to_file": config.log_to_file,
        "log_file": config.log_file
    }
    
    with open(config_path, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)
