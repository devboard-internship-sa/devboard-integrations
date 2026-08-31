from typing import Optional


def parse_bool_param(val: Optional[str]) -> Optional[bool]:
    """Safely parses string boolean query parameters."""
    if val is None or val.strip() == "":
        return None

    normalized = val.strip().lower()
    if normalized in ("true", "1", "yes", "t"):
        return True
    if normalized in ("false", "0", "no", "f"):
        return False

    raise ValueError(f"Invalid boolean value for query parameter: '{val}'")
