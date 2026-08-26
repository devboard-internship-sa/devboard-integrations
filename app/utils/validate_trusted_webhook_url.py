from typing import Optional
from urllib.parse import urlsplit

ALLOWED_DISCORD_HOSTS = {"discord.com"}
ALLOWED_SLACK_HOSTS = {"hooks.slack.com"}


def validate_trusted_webhook_url(url: Optional[str]) -> Optional[str]:
    """
    Validates that the webhook URL belongs strictly to trusted Discord or Slack endpoints.
    Blocks private IP ranges, localhost, credentials in URL, and non-HTTPS schemes.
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

    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError("Webhook URL must contain a valid hostname.")

    path = parsed.path.rstrip("/")

    if host in ALLOWED_DISCORD_HOSTS:
        if not path.startswith("/api/webhooks/"):
            raise ValueError(
                "Discord webhook URL must follow the format 'https://discord.com/api/webhooks/<id>/<token>'."
            )
        return url_str

    if host in ALLOWED_SLACK_HOSTS:
        if not path.startswith("/services/"):
            raise ValueError(
                "Slack webhook URL must follow the format 'https://hooks.slack.com/services/...'"
            )
        return url_str

    raise ValueError(
        f"Untrusted webhook host '{host}'. Only Discord ('discord.com') and Slack ('hooks.slack.com') webhooks are permitted."
    )
