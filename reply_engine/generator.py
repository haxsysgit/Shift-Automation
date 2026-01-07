"""
Reply Generator
----------------
Generates compliant reply emails for shift booking requests.
Follows the exact format required by the employer.
"""

from parser.models import Shift


# Reply template - exactly as specified by the employer
# No emojis, no extra wording, professional tone
REPLY_TEMPLATE = """Hello Shawkat,

Please can I book:

{shift_details}

Kind regards,
Arinze"""


def generate_reply(shift: Shift) -> str:
    """
    Generate a compliant reply email for a shift booking request.
    
    The reply follows the exact format required:
    - Greeting: "Hello Shawkat,"
    - Request: "Please can I book:"
    - Shift details (job, location, time, duration, school number)
    - Sign-off: "Kind regards, Arinze"
    
    Args:
        shift: The Shift object to request booking for
    
    Returns:
        Formatted reply email body (string)
    """
    # Get the shift details in the correct format
    shift_details = format_shift_for_reply(shift)
    
    # Fill in the template
    reply = REPLY_TEMPLATE.format(shift_details=shift_details)
    
    return reply


def format_shift_for_reply(shift: Shift) -> str:
    """
    Format a shift into the exact reply format required.
    
    Format:
        {JOB} – {LOCATION}
        {START} to {END}
        {DAYS} day(s) – School Number {NUMBER}
    
    Args:
        shift: Shift object to format
    
    Returns:
        Formatted string for the reply body
    """
    # Handle singular vs plural for days, and ONGOING
    if shift.is_ongoing:
        days_str = "ONGOING"
    elif shift.days == 1:
        days_str = "1 day"
    else:
        days_str = f"{shift.days} days"
    
    # Build the formatted shift details
    lines = [
        f"{shift.job_title} – {shift.location}",
        f"{shift.start_time} to {shift.end_time}",
        f"{days_str} – School Number {shift.school_number}"
    ]
    
    return "\n".join(lines)


def generate_reply_subject(original_subject: str) -> str:
    """
    Generate the reply email subject line.
    
    Standard email convention: prepend "Re: " if not already present.
    
    Args:
        original_subject: The subject of the original email
    
    Returns:
        Reply subject line
    """
    if original_subject.lower().startswith("re:"):
        return original_subject
    return f"Re: {original_subject}"


def validate_reply(reply: str) -> bool:
    """
    Validate that a reply email is correctly formatted.
    
    Checks:
    - Contains greeting
    - Contains booking request
    - Contains shift details
    - Contains sign-off
    
    Args:
        reply: The generated reply text
    
    Returns:
        True if valid, False otherwise
    """
    required_parts = [
        "Hello Shawkat",
        "Please can I book",
        "Kind regards",
        "Arinze",
        "School Number"
    ]
    
    for part in required_parts:
        if part not in reply:
            return False
    
    return True


def preview_reply(shift: Shift) -> str:
    """
    Generate a preview of the reply with additional formatting for display.
    
    Used in dry-run mode to show what would be sent.
    
    Args:
        shift: The Shift object to preview
    
    Returns:
        Formatted preview string with borders
    """
    reply = generate_reply(shift)
    
    border = "=" * 50
    preview = f"""
{border}
REPLY PREVIEW (DRY-RUN MODE)
{border}

{reply}

{border}
"""
    return preview
