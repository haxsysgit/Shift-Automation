"""
Decision Engine Rules
----------------------
Implements shift selection logic based on configurable rules.
The engine applies deterministic rules to choose the best available shift.
"""

from typing import Optional
import sys
sys.path.insert(0, '..')
from parser.models import Shift


def choose_best_shift(
    shifts: list[Shift],
    preferred_locations: list[str] = None,
    allowed_roles: list[str] = None,
    earliest_start: str = "00:00",
    latest_end: str = "23:59",
    min_days: int = 1
) -> Optional[Shift]:
    """
    Select the best shift from available options using deterministic rules.
    
    Selection priority (in order):
    1. Filter by allowed roles (if specified)
    2. Filter by time constraints
    3. Filter by minimum days
    4. Prefer ONGOING bookings (highest value)
    5. Prefer longer duration
    6. Prefer preferred locations
    7. If tie, pick first (fastest response wins)
    
    Args:
        shifts: List of available Shift objects
        preferred_locations: List of preferred location names (case-insensitive partial match)
        allowed_roles: List of allowed job titles (e.g., ["SC", "CA"])
        earliest_start: Earliest acceptable start time (HH:MM)
        latest_end: Latest acceptable end time (HH:MM)
        min_days: Minimum booking duration in days
    
    Returns:
        Best Shift object, or None if no suitable shifts
    """
    if not shifts:
        return None
    
    # Initialize defaults
    preferred_locations = preferred_locations or []
    allowed_roles = allowed_roles or ["SC", "CA", "BC"]
    
    # Convert to uppercase for comparison
    allowed_roles = [r.upper() for r in allowed_roles]
    preferred_locations_lower = [loc.lower() for loc in preferred_locations]
    
    # Step 1: Filter by allowed roles
    filtered = [s for s in shifts if s.job_title.upper() in allowed_roles]
    
    if not filtered:
        # If no shifts match allowed roles, return None
        return None
    
    # Step 2: Filter by time constraints
    filtered = [s for s in filtered if is_within_time_range(s, earliest_start, latest_end)]
    
    if not filtered:
        return None
    
    # Step 3: Filter by minimum days (ONGOING always passes)
    filtered = [s for s in filtered if s.is_ongoing or s.days >= min_days]
    
    if not filtered:
        return None
    
    # Step 4-6: Score and rank remaining shifts
    def score_shift(shift: Shift) -> tuple:
        """
        Generate a score tuple for sorting.
        Higher values = better shift.
        Returns tuple for multi-criteria sorting.
        """
        # ONGOING is highly valued (treated as 999 days)
        days_score = 999 if shift.is_ongoing else shift.days
        
        # Check if location is preferred
        location_score = 0
        for pref_loc in preferred_locations_lower:
            if pref_loc in shift.location.lower():
                location_score = 1
                break
        
        # Return tuple: (is_ongoing, days, location_preference)
        # Python sorts tuples lexicographically
        return (shift.is_ongoing, days_score, location_score)
    
    # Sort by score (descending) - best shift first
    sorted_shifts = sorted(filtered, key=score_shift, reverse=True)
    
    # Return the best shift
    return sorted_shifts[0]


def is_within_time_range(shift: Shift, earliest: str, latest: str) -> bool:
    """
    Check if a shift falls within the acceptable time range.
    
    Args:
        shift: Shift object to check
        earliest: Earliest acceptable start time (HH:MM)
        latest: Latest acceptable end time (HH:MM)
    
    Returns:
        True if shift is within range, False otherwise
    """
    try:
        start_minutes = time_to_minutes(shift.start_time)
        end_minutes = time_to_minutes(shift.end_time)
        earliest_minutes = time_to_minutes(earliest)
        latest_minutes = time_to_minutes(latest)
        
        return start_minutes >= earliest_minutes and end_minutes <= latest_minutes
    except ValueError:
        # If time parsing fails, accept the shift (fail open)
        return True


def time_to_minutes(time_str: str) -> int:
    """
    Convert HH:MM time string to minutes since midnight.
    
    Args:
        time_str: Time in HH:MM format
    
    Returns:
        Minutes since midnight
    """
    parts = time_str.split(":")
    hours = int(parts[0])
    minutes = int(parts[1]) if len(parts) > 1 else 0
    return hours * 60 + minutes


def filter_by_role(shifts: list[Shift], roles: list[str]) -> list[Shift]:
    """
    Filter shifts to only include specified roles.
    
    Args:
        shifts: List of Shift objects
        roles: List of allowed role abbreviations
    
    Returns:
        Filtered list of shifts
    """
    roles_upper = [r.upper() for r in roles]
    return [s for s in shifts if s.job_title.upper() in roles_upper]


def filter_by_location(shifts: list[Shift], locations: list[str]) -> list[Shift]:
    """
    Filter shifts to only include specified locations.
    Uses partial case-insensitive matching.
    
    Args:
        shifts: List of Shift objects
        locations: List of location names to match
    
    Returns:
        Filtered list of shifts matching any location
    """
    if not locations:
        return shifts
    
    locations_lower = [loc.lower() for loc in locations]
    result = []
    
    for shift in shifts:
        shift_loc_lower = shift.location.lower()
        for loc in locations_lower:
            if loc in shift_loc_lower:
                result.append(shift)
                break
    
    return result


def rank_shifts(shifts: list[Shift], preferred_locations: list[str] = None) -> list[Shift]:
    """
    Rank shifts by desirability without filtering.
    
    Args:
        shifts: List of Shift objects
        preferred_locations: List of preferred location names
    
    Returns:
        List of shifts sorted by desirability (best first)
    """
    preferred_locations = preferred_locations or []
    pref_lower = [loc.lower() for loc in preferred_locations]
    
    def score(shift: Shift) -> tuple:
        days_score = 999 if shift.is_ongoing else shift.days
        loc_score = 1 if any(p in shift.location.lower() for p in pref_lower) else 0
        return (shift.is_ongoing, days_score, loc_score)
    
    return sorted(shifts, key=score, reverse=True)
