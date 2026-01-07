#!/usr/bin/env python3
"""
Shift Reply Automation System (SRAS)
=====================================

Main orchestration script that:
1. Loads configuration
2. Parses email content
3. Selects the best shift
4. Generates a compliant reply
5. Handles dry-run mode and duplicate prevention

Usage:
    python main.py                          # Process default sample
    python main.py --file path/to/email.txt # Process specific email file
    python main.py --dry-run                # Force dry-run mode
    python main.py --send                   # Disable dry-run (send reply)
    python main.py --listen                 # Start live IMAP listener

Author: Arinze
"""

import argparse
import logging
import sys
from pathlib import Path
from datetime import datetime

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# Import project modules
from parser.email_parser import parse_email, extract_shifts
from parser.models import Shift
from decision_engine.rules import choose_best_shift
from reply_engine.generator import generate_reply, preview_reply, validate_reply
from storage.history import ReplyHistory
from config.loader import load_config, Config
from email_listener.imap_listener import IMAPListener, EmailMessage
from email_listener.smtp_sender import EmailSender


def setup_logging(config: Config) -> logging.Logger:
    """
    Configure logging based on config settings.
    
    Args:
        config: Config object with logging settings
    
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger("shift_automation")
    logger.setLevel(getattr(logging, config.log_level.upper(), logging.INFO))
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_format = logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s", datefmt="%H:%M:%S")
    console_handler.setFormatter(console_format)
    logger.addHandler(console_handler)
    
    # File handler (if enabled)
    if config.log_to_file:
        log_path = PROJECT_ROOT / config.log_file
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path)
        file_handler.setLevel(logging.DEBUG)
        file_format = logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s")
        file_handler.setFormatter(file_format)
        logger.addHandler(file_handler)
    
    return logger


def load_email_from_file(file_path: str) -> str:
    """
    Load email content from a file.
    
    Args:
        file_path: Path to the email text file
    
    Returns:
        Email content as string
    
    Raises:
        FileNotFoundError: If file doesn't exist
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Email file not found: {file_path}")
    
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def process_email(
    email_content: str,
    config: Config,
    history: ReplyHistory,
    logger: logging.Logger,
    email_id: str = None,
    subject: str = "SHIFT EMAIL"
) -> dict:
    """
    Process a single email through the full pipeline.
    
    This is the core orchestration function that:
    1. Parses the email to extract shifts
    2. Applies decision rules to select best shift
    3. Generates a compliant reply
    4. Records the action (prevents duplicates)
    
    Args:
        email_content: Raw plaintext email body
        config: Configuration settings
        history: Reply history for duplicate prevention
        logger: Logger instance
        email_id: Optional unique email identifier
        subject: Email subject line
    
    Returns:
        Dictionary with processing results
    """
    result = {
        "success": False,
        "shifts_found": 0,
        "selected_shift": None,
        "reply": None,
        "dry_run": config.dry_run,
        "error": None
    }
    
    # Step 1: Parse email and extract shifts
    logger.info("=" * 50)
    logger.info("SHIFT REPLY AUTOMATION SYSTEM")
    logger.info("=" * 50)
    logger.info("Parsing email content...")
    
    try:
        metadata, shifts = parse_email(email_content, email_id or "", subject)
    except Exception as e:
        logger.error(f"Failed to parse email: {e}")
        result["error"] = str(e)
        return result
    
    result["shifts_found"] = len(shifts)
    
    if not shifts:
        logger.warning("No shifts found in email")
        result["error"] = "No shifts found"
        return result
    
    logger.info(f"Found {len(shifts)} shift(s):")
    for i, shift in enumerate(shifts, 1):
        logger.info(f"  [{i}] {shift}")
    
    # Step 2: Check for duplicate processing
    if history.has_replied(metadata.email_id):
        logger.warning(f"Already processed email: {metadata.email_id}")
        result["error"] = "Duplicate email - already processed"
        return result
    
    # Step 3: Apply decision rules to select best shift
    logger.info("Applying decision rules...")
    
    selected_shift = choose_best_shift(
        shifts=shifts,
        preferred_locations=config.preferred_locations,
        allowed_roles=config.allowed_roles,
        earliest_start=config.earliest_start,
        latest_end=config.latest_end,
        min_days=config.min_days
    )
    
    if not selected_shift:
        logger.warning("No suitable shift found after applying rules")
        result["error"] = "No shift matches criteria"
        return result
    
    logger.info(f"Selected shift: {selected_shift}")
    result["selected_shift"] = str(selected_shift)
    
    # Step 4: Generate reply
    logger.info("Generating reply...")
    
    reply = generate_reply(selected_shift)
    
    # Validate reply format
    if not validate_reply(reply):
        logger.error("Generated reply failed validation")
        result["error"] = "Reply validation failed"
        return result
    
    result["reply"] = reply
    
    # Step 5: Display or send reply
    if config.dry_run:
        logger.info("DRY-RUN MODE - Reply NOT sent")
        print(preview_reply(selected_shift))
    else:
        logger.info("AUTO-REPLY MODE - Sending reply via SMTP...")
        print("\n" + "=" * 50)
        print("REPLY TO SEND:")
        print("=" * 50)
        print(reply)
        print("=" * 50 + "\n")
    
    # Step 6: Record in history
    history.record_reply(
        email_id=metadata.email_id,
        subject=subject,
        booking_date=metadata.booking_date_str,
        selected_shift=str(selected_shift),
        reply_content=reply,
        sent=not config.dry_run,
        dry_run=config.dry_run
    )
    
    result["success"] = True
    logger.info("Processing complete!")
    
    return result


def process_live_email(
    email_msg: EmailMessage,
    config: Config,
    history: ReplyHistory,
    logger: logging.Logger,
    sender: EmailSender
) -> dict:
    """
    Process a live email from IMAP listener and send reply.
    
    Args:
        email_msg: EmailMessage from IMAP listener
        config: Configuration settings
        history: Reply history for duplicate prevention
        logger: Logger instance
        sender: EmailSender for sending replies
    
    Returns:
        Dictionary with processing results
    """
    logger.info(f"Processing live email: {email_msg.subject}")
    
    # Process the email through the standard pipeline
    result = process_email(
        email_content=email_msg.body,
        config=config,
        history=history,
        logger=logger,
        email_id=email_msg.message_id,
        subject=email_msg.subject
    )
    
    # Send reply if successful and not dry-run
    if result["success"] and result["reply"] and not config.dry_run:
        sent = sender.send_shift_reply(
            reply_body=result["reply"],
            original_subject=email_msg.subject,
            original_sender=email_msg.sender,
            original_message_id=email_msg.message_id,
            dry_run=False
        )
        if sent:
            logger.info("Reply sent successfully!")
        else:
            logger.error("Failed to send reply")
            result["success"] = False
            result["error"] = "Failed to send reply"
    
    return result


def start_live_listener(config: Config, history: ReplyHistory, logger: logging.Logger) -> None:
    """
    Start the live IMAP email listener.
    
    Monitors Gmail inbox for shift emails and processes them automatically.
    
    Args:
        config: Configuration settings
        history: Reply history for duplicate prevention
        logger: Logger instance
    """
    # Validate Gmail credentials
    if not config.gmail_user or not config.gmail_app_password:
        logger.error("Gmail credentials not configured!")
        logger.error("Set GMAIL_USER and GMAIL_APP_PASSWORD in config/config.yaml")
        logger.error("Or set environment variables: GMAIL_USER, GMAIL_APP_PASSWORD")
        return
    
    # Create email sender for replies
    sender = EmailSender(config.gmail_user, config.gmail_app_password)
    
    # Define callback for when shift email is detected
    def on_shift_email(email_msg: EmailMessage):
        """Callback when shift email detected."""
        logger.info("=" * 50)
        logger.info("NEW SHIFT EMAIL DETECTED!")
        logger.info(f"Subject: {email_msg.subject}")
        logger.info(f"From: {email_msg.sender}")
        logger.info("=" * 50)
        
        process_live_email(
            email_msg=email_msg,
            config=config,
            history=history,
            logger=logger,
            sender=sender
        )
    
    # Create and start listener
    listener = IMAPListener(
        gmail_user=config.gmail_user,
        gmail_password=config.gmail_app_password,
        on_shift_email=on_shift_email
    )
    
    logger.info("Starting live email listener...")
    logger.info(f"Dry-run mode: {config.dry_run}")
    
    if config.dry_run:
        logger.info("Replies will be generated but NOT sent (dry_run=True)")
    else:
        logger.info("Replies WILL be sent automatically (dry_run=False)")
    
    # Start listening (blocks until Ctrl+C)
    listener.start_listening()


def main():
    """
    Main entry point for the Shift Reply Automation System.
    
    Parses command-line arguments and runs the email processing pipeline.
    """
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description="Shift Reply Automation System - Automatically reply to shift emails"
    )
    parser.add_argument(
        "--file", "-f",
        type=str,
        default=None,
        help="Path to email text file to process"
    )
    parser.add_argument(
        "--dry-run", "-d",
        action="store_true",
        help="Force dry-run mode (don't send reply)"
    )
    parser.add_argument(
        "--send", "-s",
        action="store_true",
        help="Disable dry-run mode (send reply)"
    )
    parser.add_argument(
        "--config", "-c",
        type=str,
        default=None,
        help="Path to config file"
    )
    parser.add_argument(
        "--list-history",
        action="store_true",
        help="List recent reply history and exit"
    )
    parser.add_argument(
        "--clear-history",
        action="store_true",
        help="Clear reply history and exit"
    )
    parser.add_argument(
        "--listen", "-l",
        action="store_true",
        help="Start live IMAP listener to monitor Gmail inbox"
    )
    
    args = parser.parse_args()
    
    # Load configuration
    config = load_config(args.config)
    
    # Override dry-run from command line
    if args.dry_run:
        config.dry_run = True
    elif args.send:
        config.dry_run = False
    
    # Setup logging
    logger = setup_logging(config)
    
    # Initialize history database
    history = ReplyHistory()
    
    # Handle history commands
    if args.list_history:
        print("\nRecent Reply History:")
        print("-" * 50)
        for record in history.get_recent_replies(10):
            print(f"ID: {record['email_id'][:16]}...")
            print(f"  Subject: {record['subject']}")
            print(f"  Date: {record['booking_date']}")
            print(f"  Shift: {record['selected_shift']}")
            print(f"  Sent: {'Yes' if record['sent'] else 'No (dry-run)'}")
            print(f"  Processed: {record['processed_at']}")
            print()
        stats = history.get_stats()
        print(f"Total: {stats['total']} | Sent: {stats['sent']} | Dry-run: {stats['dry_run']}")
        return
    
    if args.clear_history:
        confirm = input("Are you sure you want to clear all history? (yes/no): ")
        if confirm.lower() == "yes":
            deleted = history.clear_history()
            print(f"Cleared {deleted} records from history")
        else:
            print("Cancelled")
        return
    
    # Handle live listener mode
    if args.listen:
        start_live_listener(config, history, logger)
        return
    
    # Determine which email file to process
    if args.file:
        email_file = args.file
    else:
        # Default to first sample file
        samples_dir = PROJECT_ROOT / "samples"
        sample_files = list(samples_dir.glob("*.txt"))
        if sample_files:
            email_file = str(sample_files[0])
            logger.info(f"No file specified, using: {email_file}")
        else:
            logger.error("No email file specified and no samples found")
            print("Usage: python main.py --file path/to/email.txt")
            sys.exit(1)
    
    # Load email content
    try:
        email_content = load_email_from_file(email_file)
    except FileNotFoundError as e:
        logger.error(str(e))
        sys.exit(1)
    
    # Process the email
    result = process_email(
        email_content=email_content,
        config=config,
        history=history,
        logger=logger,
        subject=Path(email_file).stem.upper()
    )
    
    # Exit with appropriate code
    if result["success"]:
        logger.info("SUCCESS: Shift booking reply generated")
        sys.exit(0)
    else:
        logger.warning(f"FAILED: {result['error']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
