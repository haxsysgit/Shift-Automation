"""
SMTP Email Sender
------------------
Sends reply emails via Gmail SMTP.
Handles threading to ensure reply appears in original conversation.
"""

import smtplib
import os
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional


# Gmail SMTP settings
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

logger = logging.getLogger("shift_automation.sender")


class EmailSender:
    """
    SMTP-based email sender for Gmail.
    
    Uses TLS encryption and App Password authentication.
    Supports threading replies to original emails.
    """
    
    def __init__(self, gmail_user: str, gmail_password: str):
        """
        Initialize the email sender.
        
        Args:
            gmail_user: Gmail email address
            gmail_password: Gmail App Password
        """
        self.gmail_user = gmail_user
        self.gmail_password = gmail_password
    
    def send_reply(
        self,
        to_address: str,
        subject: str,
        body: str,
        original_message_id: Optional[str] = None,
        dry_run: bool = True
    ) -> bool:
        """
        Send a reply email.
        
        Args:
            to_address: Recipient email address
            subject: Email subject (should include "Re: " for replies)
            body: Email body text
            original_message_id: Message-ID of original email for threading
            dry_run: If True, don't actually send (just log)
        
        Returns:
            True if sent successfully, False otherwise
        """
        # Build the email message
        msg = MIMEMultipart()
        msg["From"] = self.gmail_user
        msg["To"] = to_address
        msg["Subject"] = subject
        
        # Add threading headers if replying to existing email
        if original_message_id:
            msg["In-Reply-To"] = original_message_id
            msg["References"] = original_message_id
        
        # Attach the body
        msg.attach(MIMEText(body, "plain"))
        
        # Log the email details
        logger.info(f"Preparing email to: {to_address}")
        logger.info(f"Subject: {subject}")
        logger.debug(f"Body:\n{body}")
        
        if dry_run:
            logger.info("[DRY-RUN] Email NOT sent (dry_run=True)")
            return True
        
        # Send the email
        try:
            logger.info("Connecting to Gmail SMTP...")
            with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
                server.starttls()  # Enable TLS encryption
                server.login(self.gmail_user, self.gmail_password)
                server.send_message(msg)
            
            logger.info("Email sent successfully!")
            return True
            
        except smtplib.SMTPAuthenticationError as e:
            logger.error(f"SMTP authentication failed: {e}")
            logger.error("Make sure you're using an App Password, not your regular password")
            return False
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False
    
    def send_shift_reply(
        self,
        reply_body: str,
        original_subject: str,
        original_sender: str,
        original_message_id: Optional[str] = None,
        dry_run: bool = True
    ) -> bool:
        """
        Send a shift booking reply.
        
        Convenience method that handles subject formatting
        and extracts the reply-to address.
        
        Args:
            reply_body: The generated reply text
            original_subject: Subject of the original email
            original_sender: From address of original email
            original_message_id: Message-ID for threading
            dry_run: If True, don't actually send
        
        Returns:
            True if sent successfully
        """
        # Format reply subject
        if not original_subject.lower().startswith("re:"):
            subject = f"Re: {original_subject}"
        else:
            subject = original_subject
        
        # Extract email address from "Name <email>" format
        to_address = self._extract_email(original_sender)
        
        if not to_address:
            logger.error(f"Could not extract email from: {original_sender}")
            return False
        
        return self.send_reply(
            to_address=to_address,
            subject=subject,
            body=reply_body,
            original_message_id=original_message_id,
            dry_run=dry_run
        )
    
    def _extract_email(self, sender: str) -> Optional[str]:
        """
        Extract email address from sender string.
        
        Handles formats like:
        - "user@example.com"
        - "Name <user@example.com>"
        - "Name (Team) <user@example.com>"
        """
        import re
        
        # Try to extract from angle brackets
        match = re.search(r"<([^>]+)>", sender)
        if match:
            return match.group(1)
        
        # Check if it's already just an email
        if "@" in sender and " " not in sender:
            return sender
        
        return None


def create_sender_from_config(config) -> EmailSender:
    """
    Create an email sender from configuration.
    
    Args:
        config: Config object with Gmail credentials
    
    Returns:
        Configured EmailSender instance
    """
    # Try environment variables first (more secure)
    gmail_user = os.environ.get("GMAIL_USER") or getattr(config, "gmail_user", "")
    gmail_password = os.environ.get("GMAIL_APP_PASSWORD") or getattr(config, "gmail_app_password", "")
    
    if not gmail_user or not gmail_password:
        raise ValueError("Gmail credentials not found. Set GMAIL_USER and GMAIL_APP_PASSWORD")
    
    return EmailSender(gmail_user, gmail_password)
