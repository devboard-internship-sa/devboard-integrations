from app.database.models.channel_config import ChannelConfig, ProviderEnum
from app.infrastructure.slack_client import SlackClient
from app.services.dispatchers.http_dispatcher import NotificationDispatcher

if __name__ == "__main__":
    from unittest.mock import MagicMock

    print("🚀 Sending live test notifications...")

    # Initialize dispatcher with a real or mocked SlackClient
    # If you have a real Slack Bot Token, initialize: SlackClient(bot_token="xoxb-...")
    mock_slack_client = MagicMock(spec=SlackClient)
    mock_slack_client.lookup_user_by_email.return_value = "U0BS2JCL2HH"
    dispatcher = NotificationDispatcher(slack_client=mock_slack_client)

    # Discord Live Test
    discord_channel = MagicMock(spec=ChannelConfig)
    discord_channel.is_active = True
    discord_channel.webhook_url = "https://discord.com/api/webhooks/1541410418424021002/eC4bJ77-2gE_bTYdSZMoYIqGj5cIc3kFN3WSvsSKhxMkweeCH4U0HYSddoYPD98u4_yv"
    discord_channel.provider = ProviderEnum.DISCORD
    discord_channel.events = ["sprint.started"]

    discord_event = {
        "sprint_name": "Sprint 42",
        "end_date": "2026-09-01",
    }

    discord_success = dispatcher.dispatch(
        channel=discord_channel,
        event_type="sprint.started",
        event_data=discord_event,
    )
    print(f"📡 Discord message sent: {'SUCCESS' if discord_success else 'FAILED'}")

    # Slack Live Test
    slack_channel = MagicMock(spec=ChannelConfig)
    slack_channel.is_active = True
    slack_channel.webhook_url = "https://hooks.slack.com/services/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"
    slack_channel.provider = ProviderEnum.SLACK
    slack_channel.events = ["ticket.assigned"]

    slack_event = {
        "ticket_id": "DEV-101",
        "title": "Fix Auth Token Expiry",
        "assigned_by": "Alex",
        "assigned_to_email": "sgrd.suport@gmail.com",
    }

    slack_success = dispatcher.dispatch(
        channel=slack_channel,
        event_type="ticket.assigned",
        event_data=slack_event,
    )
    print(f"📡 Slack message sent:   {'SUCCESS' if slack_success else 'FAILED'}")
