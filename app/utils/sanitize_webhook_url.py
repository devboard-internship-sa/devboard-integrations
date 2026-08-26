from urllib.parse import urlsplit


def sanitize_webhook_url(url: str) -> str:
    """Masks entire paths for known webhook providers and redacts query params."""
    try:
        parts = urlsplit(url)
        host = parts.netloc.lower()

        if "hooks.slack.com" in host:
            return f"{parts.scheme}://{parts.netloc}/***"

        if "discord.com" in host:
            return f"{parts.scheme}://{parts.netloc}/api/webhooks/***"

        return f"{parts.scheme}://{parts.netloc}/***"

    except Exception:
        return "<redacted-webhook-url>"
