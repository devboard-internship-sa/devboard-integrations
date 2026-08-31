import re
from typing import Optional
from urllib.parse import urlsplit

ALLOWED_DISCORD_HOSTS = {"discord.com"}
ALLOWED_SLACK_HOSTS = {"hooks.slack.com"}

# Discord webhooks: /api/webhooks/<snowflake_id>/<webhook_token>
DISCORD_PATH_REGEX = re.compile(r"^/api/webhooks/\d{17,20}/[A-Za-z0-9_-]+$")

# Slack incoming webhooks: /services/T<team_id>/B<bot_or_app_id>/<token>
SLACK_PATH_REGEX = re.compile(
    r"^/services/T[A-Z0-9]{8,12}/B[A-Z0-9]{8,12}/[A-Za-z0-9]{24}$"
)


def validate_trusted_webhook_url(url: Optional[str]) -> Optional[str]:
    """
    Validates that the webhook URL belongs strictly to allowlisted Discord or Slack endpoints.
    Enforces HTTPS scheme, disallows embedded credentials/ports, and validates exact path structure.
    """
    if url is None:
        return url

    url_str = str(url).strip()
    if not url_str:
        return None

    try:
        parsed = urlsplit(url_str)
    except Exception:
        raise ValueError("Invalid URL format.")

    if parsed.scheme.lower() != "https":
        raise ValueError("Webhook URL must use the HTTPS scheme.")

    if parsed.username or parsed.password:
        raise ValueError("Webhook URL must not contain embedded user credentials.")

    if parsed.port and parsed.port != 443:
        raise ValueError("Webhook URL must not specify custom non-HTTPS ports.")

    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError("Webhook URL must contain a valid hostname.")

    path = parsed.path.rstrip("/")

    if host in ALLOWED_DISCORD_HOSTS:
        if not DISCORD_PATH_REGEX.match(path):
            raise ValueError(
                "Discord webhook URL must follow the format 'https://discord.com/api/webhooks/<snowflake_id>/<token>'."
            )
        return url_str

    if host in ALLOWED_SLACK_HOSTS:
        if not SLACK_PATH_REGEX.match(path):
            raise ValueError(
                "Slack webhook URL must follow the format 'https://hooks.slack.com/services/T.../B.../...'"
            )
        return url_str

    raise ValueError(
        f"Untrusted webhook host '{host}'. Only Discord ('discord.com') and Slack ('hooks.slack.com') webhooks are permitted."
    )
