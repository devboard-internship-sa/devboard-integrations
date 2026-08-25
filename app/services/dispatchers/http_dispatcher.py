import enum
import time
from typing import Any, Dict, Optional

import httpx

from app.config.logging import logger
from app.database.models import ProviderEnum
from app.database.models.channel_config import ChannelConfig
from app.infrastructure.slack_client import SlackClient
from app.services.formatters.message_formatter import MessageFormatter


class EventTypeEnum(str, enum.Enum):
    SPRINT_STARTED = "sprint.started"
    SPRINT_COMPLETED = "sprint.completed"
    TICKET_ASSIGNED = "ticket.assigned"


class NotificationDispatcher:
    def __init__(self, slack_client: Optional[SlackClient] = None):
        self.slack_client = slack_client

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
        max_retries: Optional[int] = 3,
        base_delay: Optional[float] = 1.0,
    ) -> bool:
        """Delivers payload to webhook with exponential backoff retry logic."""
        for attempt in range(1, max_retries + 1):
            try:
                with httpx.Client(timeout=5.0) as client:
                    response = client.post(webhook_url, json=payload)
                    response.raise_for_status()
                    return True

            except httpx.HTTPError as err:
                logger.warning(
                    f"Webhook attempt {attempt}/{max_retries} failed for {webhook_url}: {err}"
                )

                if attempt < max_retries:
                    delay = base_delay * (2 ** (attempt - 1))  # 1.0s, 2.0s, 4.0s
                    time.sleep(delay)

        logger.error(
            f"Webhook delivery failed permanently to {webhook_url} after {max_retries} attempts."
        )
        return False
