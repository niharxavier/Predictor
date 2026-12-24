"""Prediction job states use database spellings, including terminal 'complete'."""

_TRANSITIONS = {
    "pending": ("running",),
    "running": ("complete", "failed"),
    "complete": (),
    "failed": (),
}


def validate_transition(current: str, target: str) -> None:
    """Reject unknown states, repeated claims and changes to terminal jobs."""
    if target not in _TRANSITIONS.get(current, ()):
        raise ValueError("Invalid prediction job transition")
