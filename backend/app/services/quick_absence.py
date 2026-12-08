from backend.app.services.bookings import eligible_absence_sessions


def list_eligible_sessions(engine, student_id: int) -> list[dict]:
    """Return the selected student's future classes that meet current notice policy."""
    return eligible_absence_sessions(engine, student_id)
