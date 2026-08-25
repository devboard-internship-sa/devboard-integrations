import enum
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

                if (
                    not user_platform_id
                    and self.slack_client
                    and event_data.get("assigned_to_email")
                ):
                    user_platform_id = self.slack_client.lookup_user_by_email(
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

    def _send_http(self, webhook_url: str, payload: Dict[str, str]) -> bool:
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.post(webhook_url, json=payload)
                response.raise_for_status()
                return True
        except httpx.HTTPError as err:
            logger.error(f"Webhook delivery failed to {webhook_url}: {err}")
            return False
