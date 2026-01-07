"""
Shift Data Models
-----------------
Defines the Pydantic models for structured shift data.
These models ensure data validation and type safety throughout the system.
"""

from pydantic import BaseModel, Field
from datetime import date
from typing import Optional


class Shift(BaseModel):
    """
    Represents a single shift extracted from an email.
    
    Attributes:
        job_title: Role abbreviation (SC = School Cleaning, CA = Catering Assistant, BC = Building Cleaning)
        location: School/venue name (e.g., "Elmhurst", "London D&E UTC")
        start_time: Shift start time in HH:MM format (24-hour)
        end_time: Shift end time in HH:MM format (24-hour)
        days: Duration of booking in days (0 = ONGOING)
        school_number: Unique identifier for the school
        booking_date: The date the shift is for
        is_ongoing: True if this is an ongoing (indefinite) booking
    """
    job_title: str = Field(..., description="Role: SC, CA, or BC")
    location: str = Field(..., description="School or venue name")
    start_time: str = Field(..., description="Start time in HH:MM format")
    end_time: str = Field(..., description="End time in HH:MM format")
    days: int = Field(..., description="Duration in days (0 if ONGOING)")
    school_number: str = Field(..., description="School identifier number")
    booking_date: Optional[date] = Field(None, description="Date of the booking")
    is_ongoing: bool = Field(False, description="True if booking is ONGOING")

    def __str__(self) -> str:
        """Human-readable string representation of the shift."""
        days_str = "ONGOING" if self.is_ongoing else f"{self.days} day(s)"
        return f"{self.job_title} – {self.location} | {self.start_time} to {self.end_time} | {days_str} | School #{self.school_number}"

    def to_reply_format(self) -> str:
        """
        Format the shift for the reply email body.
        Returns the exact format required by the employer.
        """
        # Handle singular vs plural for days
        days_str = "ONGOING" if self.is_ongoing else f"{self.days} day(s)"
        
        return f"""{self.job_title} – {self.location}
{self.start_time} to {self.end_time}
{days_str} – School Number {self.school_number}"""


class EmailMetadata(BaseModel):
    """
    Metadata about the processed email for tracking and duplicate prevention.
    
    Attributes:
        email_id: Unique identifier for the email (Message-ID header or hash)
        subject: Email subject line
        sender: Sender email address
        received_at: Timestamp when the email was received
        booking_date_str: Raw booking date string from email (e.g., "Wednesday 07/01/2026")
    """
    email_id: str = Field(..., description="Unique email identifier")
    subject: str = Field(..., description="Email subject line")
    sender: str = Field(default="", description="Sender email address")
    received_at: Optional[str] = Field(None, description="Timestamp when received")
    booking_date_str: str = Field(default="", description="Raw booking date string from email")
