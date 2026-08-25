from typing import Optional

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from app.config.logging import logger


class SlackClient:
    def __init__(self, bot_token: str):
        self.slack_client = WebClient(token=bot_token)

    def lookup_user_by_email(self, email: str) -> Optional[str]:
        """Look up a user's Slack ID using their email address."""
        if not email:
            return None

        try:
            response = self.slack_client.users_lookupByEmail(email=email)
            return response["user"]["id"]
        except SlackApiError as e:
            logger.warning(f"Error finding user for {email}: {e.response['error']}")
            return None
