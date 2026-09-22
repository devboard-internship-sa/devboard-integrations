import random
import time
from typing import Any, Dict

import httpx

from app.config.logging import logger
from app.database.event_type_enum import EventTypeEnum
from app.database.models import ProviderEnum
from app.database.models.channel_config import ChannelConfig
from app.infrastructure.slack_client import SlackClient
from app.services.formatters.message_formatter import MessageFormatter
from app.utils.sanitize_webhook_url import sanitize_webhook_url


class NotificationDispatcher:
    def dispatch(
        self,
        channel: ChannelConfig,
        event_type: str,
        event_data: Dict[str, Any],
    ) -> bool:
        """
        Evaluate channel eligibility, resolve user mentions, format the event message
        and dispatch the notification payload to the target channel webhook.
        """
        if not channel.is_active or not channel.webhook_url:
            return False

        if channel.events and event_type not in channel.events:
            return False

        user_platform_id = None
        if event_type == EventTypeEnum.TICKET_ASSIGNED:
            if channel.provider == ProviderEnum.DISCORD:
                user_platform_id = event_data.get("assigned_to_discord_id")

            elif channel.provider == ProviderEnum.SLACK:
                user_platform_id = event_data.get("assigned_to_slack_id")

                channel_bot_token = (
                    channel.config.get("bot_token") if channel.config else None
                )

                if (
                    not user_platform_id
                    and channel_bot_token
                    and event_data.get("assigned_to_email")
                ):
                    slack_client = SlackClient(bot_token=channel_bot_token)
                    user_platform_id = slack_client.lookup_user_by_email(
                        event_data["assigned_to_email"]
                    )

        formatter = MessageFormatter(provider=channel.provider.value)
        payload = None
        if event_type == EventTypeEnum.SPRINT_STARTED:
            payload = formatter.format_sprint_started(data=event_data)
        elif event_type == EventTypeEnum.SPRINT_COMPLETED:
            payload = formatter.format_sprint_completed(data=event_data)
        elif event_type == EventTypeEnum.TICKET_ASSIGNED:
            payload = formatter.format_ticket_assigned(
                data=event_data, user_id=user_platform_id
            )

        if not payload:
            return False

        return self._send_http(webhook_url=channel.webhook_url, payload=payload)

    def _send_http(
        self,
        webhook_url: str,
        payload: Dict[str, str],
        max_retries: int = 3,
        base_delay: float = 1.0,
    ) -> bool:
        """
        Delivers payload to webhook with jittered exponential retries for timeouts, 5xx, and 429.
        Non-retryable 4xx client errors abort immediately.
        """
        safe_url = sanitize_webhook_url(webhook_url)

        with httpx.Client(follow_redirects=False, timeout=5.0) as client:
            for attempt in range(1, max_retries + 1):
                try:
                    logger.info(
                        f"Posting webhook to {safe_url} (attempt {attempt}/{max_retries})"
                    )
                    response = client.post(webhook_url, json=payload)
                    response.raise_for_status()
                    return True

                except httpx.HTTPStatusError as err:
                    code = err.response.status_code
                    if 400 <= code < 500 and code != 429:
                        logger.error(
                            f"Permanent client error ({code}) delivering webhook to {safe_url}: {err}"
                        )
                        return False

                    logger.warning(
                        f"Attempt {attempt}/{max_retries}: Transient status ({code}) delivering webhook to {safe_url}: {err}"
                    )

                except (httpx.TimeoutException, httpx.NetworkError) as err:
                    logger.warning(
                        f"Attempt {attempt}/{max_retries}: Transient network/timeout error delivering webhook to {safe_url}: {err}"
                    )

                except httpx.HTTPError as err:
                    logger.error(
                        f"Attempt {attempt}/{max_retries}: Unexpected HTTP error delivering webhook to {safe_url}: {err}"
                    )

                if attempt < max_retries:
                    sleep_duration = base_delay * (2 ** (attempt - 1)) + random.uniform(
                        0.1, 0.5
                    )
                    time.sleep(sleep_duration)

        logger.error(
            f"Webhook delivery failed permanently to {safe_url} after {max_retries} attempts."
        )
        return False
