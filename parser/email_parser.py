"""
Email Parser
-------------
Parses plaintext shift emails and extracts structured shift data.
Uses regex patterns to identify booking sections and shift rows.
"""

import re
from datetime import datetime
from typing import Optional
from .models import Shift, EmailMetadata


# Regex pattern to find booking date header
# Matches: "Bookings Wednesday 07/01/2026:-" or "Bookings Thursday 08/01/2026: -"
BOOKING_HEADER_PATTERN = re.compile(
    r"(?:Bookings?|Extra booking)\s+\w+\s+(\d{2}/\d{2}/\d{4})\s*:\s*-",
    re.IGNORECASE
)

# Regex pattern to match shift rows
# Format: JOB LOCATION START END DAYS|ONGOING School Number NUMBER
# Examples:
#   SC Elmhurst 06:00 09:00 1 days School Number 23
#   CA London D&E UTC 10:30 15:00 ONGOING School Number 117
#   CA Ranelagh* 12:00 14:00 10 days School Number 60
SHIFT_ROW_PATTERN = re.compile(
    r"^(SC|CA|BC)\s+"           # Job title (SC, CA, BC)
    r"(.+?)\s+"                  # Location (greedy but stops at time)
    r"(\d{1,2}:\d{2})\s+"        # Start time (HH:MM)
    r"(\d{1,2}:\d{2})\s+"        # End time (HH:MM)
    r"(ONGOING|\d+)\s*(?:days?)?\s+"  # Duration (ONGOING or number)
    r"School\s+Number\s+(\d+)",  # School number
    re.IGNORECASE | re.MULTILINE
)

# Pattern to detect end of shift section (dashed line separator)
END_SECTION_PATTERN = re.compile(r"-{10,}")


def parse_booking_date(date_str: str) -> Optional[datetime]:
    """
    Parse a date string in DD/MM/YYYY format.
    
    Args:
        date_str: Date string like "07/01/2026"
    
    Returns:
        datetime object or None if parsing fails
    """
    try:
        return datetime.strptime(date_str, "%d/%m/%Y").date()
    except ValueError:
        return None


def extract_booking_section(email_body: str) -> tuple[str, str]:
    """
    Extract the booking section from the email body.
    
    Args:
        email_body: Full plaintext email content
    
    Returns:
        Tuple of (booking_date_str, booking_section_text)
    """
    # Find the booking header
    header_match = BOOKING_HEADER_PATTERN.search(email_body)
    if not header_match:
        return ("", "")
    
    booking_date_str = header_match.group(1)
    
    # Get text starting from the header
    start_pos = header_match.end()
    remaining_text = email_body[start_pos:]
    
    # Find the end of the booking section (dashed line)
    end_match = END_SECTION_PATTERN.search(remaining_text)
    if end_match:
        booking_section = remaining_text[:end_match.start()]
    else:
        # If no dashed line found, take a reasonable chunk
        booking_section = remaining_text[:1000]
    
    return (booking_date_str, booking_section)


def parse_shift_row(line: str, booking_date: Optional[datetime] = None) -> Optional[Shift]:
    """
    Parse a single shift row into a Shift object.
    
    Args:
        line: A single line from the email that may contain shift data
        booking_date: The date extracted from the booking header
    
    Returns:
        Shift object if parsing succeeds, None otherwise
    """
    match = SHIFT_ROW_PATTERN.search(line)
    if not match:
        return None
    
    job_title = match.group(1).upper()
    location = match.group(2).strip()
    start_time = match.group(3)
    end_time = match.group(4)
    duration_str = match.group(5).upper()
    school_number = match.group(6)
    
    # Handle ONGOING vs numeric days
    is_ongoing = duration_str == "ONGOING"
    days = 0 if is_ongoing else int(duration_str)
    
    # Normalize times to HH:MM format (ensure 2-digit hours)
    start_time = normalize_time(start_time)
    end_time = normalize_time(end_time)
    
    return Shift(
        job_title=job_title,
        location=location,
        start_time=start_time,
        end_time=end_time,
        days=days,
        school_number=school_number,
        booking_date=booking_date,
        is_ongoing=is_ongoing
    )


def normalize_time(time_str: str) -> str:
    """
    Normalize time to HH:MM format (24-hour, zero-padded).
    
    Args:
        time_str: Time string like "6:00" or "06:00"
    
    Returns:
        Normalized time string like "06:00"
    """
    parts = time_str.split(":")
    if len(parts) == 2:
        hour = parts[0].zfill(2)
        minute = parts[1].zfill(2)
        return f"{hour}:{minute}"
    return time_str


def extract_shifts(email_body: str) -> list[Shift]:
    """
    Extract all shifts from an email body.
    
    This is the main parsing function that:
    1. Finds the booking section
    2. Extracts the booking date
    3. Parses each shift row
    4. Returns a list of validated Shift objects
    
    Args:
        email_body: Full plaintext email content
    
    Returns:
        List of Shift objects (empty if no shifts found)
    """
    shifts = []
    
    # Extract the booking section
    booking_date_str, booking_section = extract_booking_section(email_body)
    
    if not booking_section:
        return shifts
    
    # Parse the booking date
    booking_date = parse_booking_date(booking_date_str)
    
    # Process each line in the booking section
    for line in booking_section.split("\n"):
        line = line.strip()
        if not line:
            continue
        
        # Skip header row
        if "Job title" in line and "Location" in line:
            continue
        
        # Try to parse as a shift row
        shift = parse_shift_row(line, booking_date)
        if shift:
            shifts.append(shift)
    
    return shifts


def parse_email(email_body: str, email_id: str = "", subject: str = "") -> tuple[EmailMetadata, list[Shift]]:
    """
    Parse a complete shift email.
    
    This is the high-level API that combines metadata extraction
    and shift parsing into a single call.
    
    Args:
        email_body: Full plaintext email content
        email_id: Unique identifier for the email (for tracking)
        subject: Email subject line
    
    Returns:
        Tuple of (EmailMetadata, list of Shifts)
    """
    # Extract booking date for metadata
    booking_date_str, _ = extract_booking_section(email_body)
    
    # Create metadata
    metadata = EmailMetadata(
        email_id=email_id or generate_email_id(email_body),
        subject=subject,
        booking_date_str=booking_date_str
    )
    
    # Extract shifts
    shifts = extract_shifts(email_body)
    
    return (metadata, shifts)


def generate_email_id(email_body: str) -> str:
    """
    Generate a unique ID for an email based on its content.
    Used when no Message-ID header is available.
    
    Args:
        email_body: Full email content
    
    Returns:
        Hash-based unique identifier
    """
    import hashlib
    # Use first 500 chars + length to generate a reasonably unique hash
    content = email_body[:500] + str(len(email_body))
    return hashlib.sha256(content.encode()).hexdigest()[:16]
