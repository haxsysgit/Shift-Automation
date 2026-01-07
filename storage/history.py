"""
Reply History Storage
----------------------
Handles tracking of processed emails to prevent duplicate replies.
Uses SQLite for persistent storage.
"""

import sqlite3
import os
from datetime import datetime
from typing import Optional
from pathlib import Path


class ReplyHistory:
    """
    Manages reply history to prevent duplicate responses.
    
    Features:
    - SQLite-based persistent storage
    - Track processed emails by ID
    - Store selected shift and reply content
    - Query history for audit purposes
    """
    
    def __init__(self, db_path: str = None):
        """
        Initialize the reply history database.
        
        Args:
            db_path: Path to SQLite database file. Defaults to storage/reply_history.db
        """
        if db_path is None:
            # Default to storage directory relative to this file
            storage_dir = Path(__file__).parent
            db_path = storage_dir / "reply_history.db"
        
        self.db_path = str(db_path)
        self._init_database()
    
    def _init_database(self) -> None:
        """Create the database tables if they don't exist."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS replies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email_id TEXT UNIQUE NOT NULL,
                    subject TEXT,
                    booking_date TEXT,
                    selected_shift TEXT,
                    reply_content TEXT,
                    processed_at TEXT NOT NULL,
                    sent BOOLEAN DEFAULT 0,
                    dry_run BOOLEAN DEFAULT 0
                )
            """)
            conn.commit()
    
    def has_replied(self, email_id: str) -> bool:
        """
        Check if we've already processed/replied to an email.
        
        Args:
            email_id: Unique identifier for the email
        
        Returns:
            True if already processed, False otherwise
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT 1 FROM replies WHERE email_id = ?",
                (email_id,)
            )
            return cursor.fetchone() is not None
    
    def record_reply(
        self,
        email_id: str,
        subject: str,
        booking_date: str,
        selected_shift: str,
        reply_content: str,
        sent: bool = False,
        dry_run: bool = True
    ) -> bool:
        """
        Record a reply in the history database.
        
        Args:
            email_id: Unique email identifier
            subject: Email subject line
            booking_date: Booking date from the email
            selected_shift: String representation of selected shift
            reply_content: Full reply email content
            sent: Whether the reply was actually sent
            dry_run: Whether this was a dry-run
        
        Returns:
            True if recorded successfully, False if duplicate
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO replies 
                    (email_id, subject, booking_date, selected_shift, reply_content, processed_at, sent, dry_run)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    email_id,
                    subject,
                    booking_date,
                    selected_shift,
                    reply_content,
                    datetime.now().isoformat(),
                    sent,
                    dry_run
                ))
                conn.commit()
                return True
        except sqlite3.IntegrityError:
            # Duplicate email_id - already processed
            return False
    
    def get_reply_record(self, email_id: str) -> Optional[dict]:
        """
        Get the reply record for a specific email.
        
        Args:
            email_id: Unique email identifier
        
        Returns:
            Dictionary with reply details, or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM replies WHERE email_id = ?",
                (email_id,)
            )
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None
    
    def get_recent_replies(self, limit: int = 10) -> list[dict]:
        """
        Get the most recent reply records.
        
        Args:
            limit: Maximum number of records to return
        
        Returns:
            List of reply record dictionaries
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM replies ORDER BY processed_at DESC LIMIT ?",
                (limit,)
            )
            return [dict(row) for row in cursor.fetchall()]
    
    def clear_history(self) -> int:
        """
        Clear all reply history records.
        USE WITH CAUTION - this cannot be undone.
        
        Returns:
            Number of records deleted
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM replies")
            deleted = cursor.rowcount
            conn.commit()
            return deleted
    
    def get_stats(self) -> dict:
        """
        Get statistics about reply history.
        
        Returns:
            Dictionary with total, sent, and dry_run counts
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM replies")
            total = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM replies WHERE sent = 1")
            sent = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM replies WHERE dry_run = 1")
            dry_run = cursor.fetchone()[0]
            
            return {
                "total": total,
                "sent": sent,
                "dry_run": dry_run
            }
