import uuid
from typing import List, Optional

from app.database.models import ChannelConfig
from app.database.repositories.channel_repository import (
    ChannelConfigRepository,
)
from app.schemas.channel import ChannelConfigCreate, ChannelConfigUpdate


class ChannelConfigService:
    def __init__(self, repository: ChannelConfigRepository):
        self.repository = repository

    def list_channels_by_project(
        self, project_id: uuid.UUID, is_active: bool = True
    ) -> List[ChannelConfig]:
        return self.repository.list_by_project(
            project_id=project_id, is_active=is_active
        )

    def get_channel(self, channel_id: uuid.UUID) -> Optional[ChannelConfig]:
        return self.repository.get_by_id(channel_id=channel_id)

    def create_channel(self, data: ChannelConfigCreate) -> ChannelConfig:
        channel = ChannelConfig(
            project_id=data.project_id,
            team_id=data.team_id,
            provider=data.provider,
            name=data.name,
            webhook_url=data.webhook_url,
            config=data.config,
            events=data.events,
            is_active=data.is_active,
        )
        return self.repository.create(channel)

    def update_channel(
        self, channel_id: uuid.UUID, data: ChannelConfigUpdate
    ) -> Optional[ChannelConfig]:
        channel = self.repository.get_by_id(channel_id=channel_id)
        if not channel:
            return None

        update_dict = data.model_dump(exclude_unset=True)
        return self.repository.update(channel=channel, update_data=update_dict)

    def delete_channel(self, channel_id: uuid.UUID) -> bool:
        return self.repository.delete(channel_id=channel_id)
