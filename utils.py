import datetime

def format_work_hours(check_in_time: datetime.datetime, check_out_time: datetime.datetime) -> str:
    """Calculates time difference and returns human-readable hours and minutes."""
    duration = check_out_time - check_in_time
    total_seconds = int(duration.total_seconds())

    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60

    if hours > 0:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"