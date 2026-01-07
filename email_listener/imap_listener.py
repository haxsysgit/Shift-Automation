"""
IMAP Email Listener
--------------------
Real-time Gmail shift email detector using UID tracking and IMAP IDLE.
Detects new emails within seconds of arrival.
"""

import imaplib
import email
from email.header import decode_header
import time
import logging
import os
import select
from datetime import datetime, timedelta
from typing import Callable, Optional, Set
from dataclasses import dataclass


# ======================
# CONFIG
# ======================

IMAP_SERVER = "imap.gmail.com"
IMAP_PORT = 993

# Only process emails from these domains/addresses
VALID_SENDER_DOMAINS = [
    "temphero.com",
    "tss.uk.com",
    "elenasuludavid@gmail.com",  # For testing
]

# Subject must contain one of these patterns
SHIFT_SUBJECT_PATTERNS = [
    "shift",
    "catering",
    "booking",
    "bookings",
    "urgent",
    "morning",
    "cleaning",
    "please do not call",
]

# How often to poll if IDLE fails (seconds)
POLL_INTERVAL = 10

# IDLE timeout before refresh (seconds)
IDLE_TIMEOUT = 60 * 5  # 5 minutes


logger = logging.getLogger("shift_automation.listener")


# ======================
# DATA MODEL
# ======================

@dataclass
class EmailMessage:
    uid: str
    message_id: str
    subject: str
    sender: str
    body: str
    date: str


# ======================
# LISTENER
# ======================

class IMAPListener:
    """
    Real-time IMAP listener using UID tracking.
    
    How it works:
    1. On startup, records the highest UID in inbox
    2. Uses IMAP IDLE for push notifications (real-time)
    3. Falls back to polling if IDLE unavailable
    4. Only fetches emails with UID > last_seen_uid
    """
    
    def __init__(
        self,
        gmail_user: str,
        gmail_password: str,
        on_shift_email: Callable[[EmailMessage], None],
    ):
        self.gmail_user = gmail_user
        self.gmail_password = gmail_password
        self.on_shift_email = on_shift_email
        self.connection: Optional[imaplib.IMAP4_SSL] = None
        self.running = False
        self.last_seen_uid: int = 0
        self.processed_uids: Set[int] = set()
        self.supports_idle: bool = False

    # ------------------
    # CONNECTION
    # ------------------

    def connect(self) -> bool:
        """Connect to Gmail IMAP and initialize UID tracking."""
        try:
            logger.info(f"Connecting to Gmail IMAP as {self.gmail_user}...")
            self.connection = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT)
            self.connection.login(self.gmail_user, self.gmail_password)
            
            # Select INBOX and get UIDNEXT
            status, data = self.connection.select("INBOX")
            if status != "OK":
                logger.error("Failed to select INBOX")
                return False
            
            # Check if server supports IDLE
            self.supports_idle = self._check_idle_support()
            
            # Get current highest UID to establish baseline
            self._initialize_uid_tracking()
            
            logger.info(f"Connected successfully. Last UID: {self.last_seen_uid}")
            logger.info(f"IDLE support: {self.supports_idle}")
            return True
            
        except imaplib.IMAP4.error as e:
            logger.error(f"IMAP login failed: {e}")
            logger.error("Ensure you're using an App Password, not regular password")
            return False
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False

    def disconnect(self) -> None:
        """Disconnect from IMAP server."""
        if self.connection:
            try:
                self.connection.close()
                self.connection.logout()
            except Exception:
                pass
            self.connection = None

    def _check_idle_support(self) -> bool:
        """Check if server supports IMAP IDLE command."""
        try:
            status, caps = self.connection.capability()
            if status == "OK" and caps:
                cap_str = caps[0].decode() if isinstance(caps[0], bytes) else str(caps[0])
                return "IDLE" in cap_str.upper()
        except Exception:
            pass
        return False

    def _initialize_uid_tracking(self) -> None:
        """Initialize UID tracking and process recent unread shift emails."""
        try:
            # Search for all emails and get UIDs
            status, data = self.connection.uid("SEARCH", None, "ALL")
            if status == "OK" and data[0]:
                uids = data[0].split()
                if uids:
                    # Get the highest UID as our starting point
                    self.last_seen_uid = int(uids[-1])
                    
            # Check recent emails from today on startup
            # This catches emails that arrived while listener was offline
            self._check_recent_emails()
                    
        except Exception as e:
            logger.warning(f"Could not initialize UID tracking: {e}")
            self.last_seen_uid = 0
    
    def _check_recent_emails(self) -> None:
        """Check recent emails (last 2 hours) on startup to catch missed shift emails."""
        try:
            # Search for emails from today
            today = datetime.now().strftime("%d-%b-%Y")
            status, data = self.connection.uid("SEARCH", None, f"SINCE {today}")
            
            if status != "OK" or not data[0]:
                logger.info("No recent emails found")
                return
            
            recent_uids = data[0].split()
            if not recent_uids:
                return
            
            # Only check the last 15 emails from today
            uids_to_check = recent_uids[-15:]
            logger.info(f"Checking {len(uids_to_check)} recent email(s) from today...")
            
            for uid_bytes in uids_to_check:
                uid = int(uid_bytes)
                if uid in self.processed_uids:
                    continue
                    
                email_msg = self.fetch_email_by_uid(uid)
                if not email_msg:
                    continue
                
                # Mark as processed
                self.processed_uids.add(uid)
                
                # Check if it's a shift email
                if self.is_shift_email(email_msg.subject, email_msg.sender):
                    logger.info("=" * 50)
                    logger.info("🔔 SHIFT EMAIL FOUND ON STARTUP!")
                    logger.info(f"Subject: {email_msg.subject}")
                    logger.info(f"From: {email_msg.sender}")
                    logger.info("=" * 50)
                    
                    try:
                        self.on_shift_email(email_msg)
                    except Exception as e:
                        logger.error(f"Callback error: {e}")
                        
        except Exception as e:
            logger.error(f"Error checking recent emails: {e}")

    # ------------------
    # EMAIL PARSING
    # ------------------

    def _decode_header(self, value) -> str:
        """Safely decode email header."""
        if not value:
            return ""
        try:
            decoded = decode_header(value)
            parts = []
            for part, enc in decoded:
                if isinstance(part, bytes):
                    parts.append(part.decode(enc or "utf-8", errors="replace"))
                else:
                    parts.append(str(part))
            return "".join(parts)
        except Exception:
            return str(value) if value else ""

    def _extract_body(self, msg: email.message.Message) -> str:
        """Extract plaintext body from email."""
        try:
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        payload = part.get_payload(decode=True)
                        if payload:
                            charset = part.get_content_charset() or "utf-8"
                            return payload.decode(charset, errors="replace")
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    charset = msg.get_content_charset() or "utf-8"
                    return payload.decode(charset, errors="replace")
        except Exception as e:
            logger.debug(f"Body extraction error: {e}")
        return ""

    # ------------------
    # EMAIL FILTERING
    # ------------------

    def is_shift_email(self, subject: str, sender: str) -> bool:
        """
        Check if email is a valid shift notification.
        
        STRICT: Sender domain MUST be temphero.com or tss.uk.com
        AND subject must contain shift-related keywords.
        """
        subject_lower = subject.lower()
        sender_lower = sender.lower()

        # Extract email address from "Name <email@domain>"
        if "<" in sender_lower and ">" in sender_lower:
            sender_lower = sender_lower.split("<")[-1].split(">")[0]

        # Check sender domain
        sender_valid = any(domain in sender_lower for domain in VALID_SENDER_DOMAINS)
        if not sender_valid:
            return False

        # Check subject pattern
        subject_valid = any(p in subject_lower for p in SHIFT_SUBJECT_PATTERNS)
        return subject_valid

    # ------------------
    # EMAIL FETCHING
    # ------------------

    def fetch_email_by_uid(self, uid: int) -> Optional[EmailMessage]:
        """Fetch a single email by UID."""
        try:
            status, data = self.connection.uid("FETCH", str(uid), "(RFC822)")
            if status != "OK" or not data or not data[0]:
                return None

            # Handle response format
            raw = None
            for item in data:
                if isinstance(item, tuple) and len(item) >= 2:
                    raw = item[1]
                    break
            
            if not raw or not isinstance(raw, bytes):
                return None

            msg = email.message_from_bytes(raw)

            return EmailMessage(
                uid=str(uid),
                message_id=msg.get("Message-ID", str(uid)),
                subject=self._decode_header(msg.get("Subject")),
                sender=self._decode_header(msg.get("From")),
                body=self._extract_body(msg),
                date=msg.get("Date", ""),
            )
        except Exception as e:
            logger.error(f"Fetch failed for UID {uid}: {e}")
            return None

    def check_new_emails(self) -> int:
        """
        Check for new emails using UID search.
        
        Searches for emails with UID > last_seen_uid.
        Returns number of new shift emails found.
        """
        count = 0
        try:
            # Search for emails with UID greater than last seen
            search_criteria = f"UID {self.last_seen_uid + 1}:*"
            status, data = self.connection.uid("SEARCH", None, search_criteria)
            
            if status != "OK" or not data[0]:
                return 0

            new_uids = [int(uid) for uid in data[0].split() if int(uid) > self.last_seen_uid]
            
            if not new_uids:
                return 0

            logger.info(f"Found {len(new_uids)} new email(s) to check")

            for uid in new_uids:
                # Skip if already processed
                if uid in self.processed_uids:
                    continue

                # Update last seen UID
                if uid > self.last_seen_uid:
                    self.last_seen_uid = uid

                # Mark as processed
                self.processed_uids.add(uid)

                # Fetch the email
                email_msg = self.fetch_email_by_uid(uid)
                if not email_msg:
                    continue

                # Log all new emails for debugging
                logger.debug(f"New email: {email_msg.subject[:50]}... from {email_msg.sender}")

                # Check if it's a shift email
                if self.is_shift_email(email_msg.subject, email_msg.sender):
                    logger.info("=" * 50)
                    logger.info("🔔 SHIFT EMAIL DETECTED!")
                    logger.info(f"Subject: {email_msg.subject}")
                    logger.info(f"From: {email_msg.sender}")
                    logger.info("=" * 50)
                    
                    # Trigger callback
                    try:
                        self.on_shift_email(email_msg)
                        count += 1
                    except Exception as e:
                        logger.error(f"Callback error: {e}")

        except Exception as e:
            logger.error(f"Email check error: {e}")
            # Try to reconnect on error
            self._try_reconnect()

        return count

    def _try_reconnect(self) -> bool:
        """Attempt to reconnect after connection loss."""
        logger.info("Attempting to reconnect...")
        self.disconnect()
        time.sleep(2)
        return self.connect()

    # ------------------
    # IDLE (PUSH NOTIFICATIONS)
    # ------------------

    def wait_for_new_email_idle(self, timeout: int = 60) -> bool:
        """
        Use IMAP IDLE to wait for new emails (push notification).
        
        Returns True if new email notification received.
        """
        if not self.supports_idle:
            return False

        try:
            # Send IDLE command
            tag = self.connection._new_tag().decode()
            self.connection.send(f"{tag} IDLE\r\n".encode())
            
            # Wait for continuation response
            response = self.connection.readline()
            if b"+" not in response:
                return False

            # Wait for new email notification or timeout
            # Use select to wait on socket with timeout
            sock = self.connection.socket()
            readable, _, _ = select.select([sock], [], [], timeout)
            
            # Send DONE to exit IDLE
            self.connection.send(b"DONE\r\n")
            
            # Read remaining responses
            while True:
                line = self.connection.readline()
                if tag.encode() in line:
                    break

            return len(readable) > 0

        except Exception as e:
            logger.debug(f"IDLE error (falling back to polling): {e}")
            return False

    # ------------------
    # MAIN LOOP
    # ------------------

    def start_listening(self) -> None:
        """
        Start the email listener.
        
        Uses IMAP IDLE for real-time detection, falls back to polling.
        """
        if not self.connect():
            logger.error("Failed to connect. Exiting.")
            return

        self.running = True
        
        print()
        print("=" * 60)
        print("  SHIFT EMAIL LISTENER - RUNNING")
        print("=" * 60)
        print(f"  Account: {self.gmail_user}")
        print(f"  Mode: {'IDLE (real-time)' if self.supports_idle else 'Polling'}")
        print(f"  Tracking UIDs > {self.last_seen_uid}")
        print()
        print("  Waiting for shift emails from temphero.com...")
        print("  Press Ctrl+C to stop")
        print("=" * 60)
        print()

        try:
            while self.running:
                # Check for new emails
                new_count = self.check_new_emails()
                
                if new_count > 0:
                    logger.info(f"Processed {new_count} shift email(s)")

                # Wait for next email
                if self.supports_idle:
                    # Use IDLE for real-time (up to 60s, then refresh)
                    got_notification = self.wait_for_new_email_idle(timeout=IDLE_TIMEOUT)
                    if got_notification:
                        logger.debug("IDLE notification received")
                else:
                    # Fall back to polling
                    time.sleep(POLL_INTERVAL)
                    
                # Keep connection alive
                try:
                    self.connection.noop()
                except Exception:
                    self._try_reconnect()

        except KeyboardInterrupt:
            print("\n")
            logger.info("Listener stopped by user")
        except Exception as e:
            logger.error(f"Listener error: {e}")
        finally:
            self.running = False
            self.disconnect()
            logger.info("Disconnected from Gmail")

    def stop(self) -> None:
        """Stop the listener."""
        self.running = False


# ======================
# FACTORY
# ======================

def create_listener_from_config(config, callback) -> IMAPListener:
    """Create listener from config object."""
    gmail_user = os.environ.get("GMAIL_USER") or getattr(config, "gmail_user", "")
    gmail_password = os.environ.get("GMAIL_APP_PASSWORD") or getattr(config, "gmail_app_password", "")

    if not gmail_user or not gmail_password:
        raise RuntimeError("Missing Gmail credentials in config or environment")

    return IMAPListener(
        gmail_user=gmail_user,
        gmail_password=gmail_password,
        on_shift_email=callback,
    )
