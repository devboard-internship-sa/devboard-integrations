import uuid
from typing import Any, Dict, List, Optional

from app.database.models import ChannelConfig
from app.database.repositories.channel_repository import (
    ChannelConfigRepository,
)
from app.schemas.channel import (
    ChannelConfigCreate,
    ChannelConfigResponse,
    ChannelConfigUpdate,
    PaginatedChannelResponse,
)


class ChannelConfigService:
    def __init__(self, repository: ChannelConfigRepository):
        self.repository = repository

    def list_channels_by_project(
        self,
        project_id: str,
        is_active: Optional[bool] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """Fetches paginated channels (optionally filtered by active status) and returns serialized response."""
        channels, total = self.repository.list_by_project(
            project_id=project_id, is_active=is_active, limit=limit, offset=offset
        )

        items = [
            ChannelConfigResponse.model_validate(c).model_dump(mode="json")
            for c in channels
        ]

        return PaginatedChannelResponse(
            items=items, total=total, limit=limit, offset=offset
        ).model_dump(mode="json")

    def get_channel(self, channel_id: uuid.UUID) -> Optional[ChannelConfig]:
        return self.repository.get_by_id(channel_id=channel_id)

    def create_channel(
        self, project_id: uuid.UUID, raw_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validates payload, creates channel with path-scoped project_id, and returns response."""
        payload = ChannelConfigCreate.model_validate(raw_data)

        channel_data = payload.model_dump()
        channel = ChannelConfig(project_id=project_id, **channel_data)

        created = self.repository.create(channel)
        return ChannelConfigResponse.model_validate(created).model_dump(mode="json")

    def update_channel(
        self, channel_id: uuid.UUID, project_id: uuid.UUID, raw_data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Validates ownership, applies updates, and returns serialized response."""
        channel = self.repository.get_by_id(channel_id=channel_id)
        if not channel or channel.project_id != project_id:
            return None

        payload = ChannelConfigUpdate.model_validate(raw_data)
        update_dict = payload.model_dump(mode="json", exclude_unset=True)
        updated = self.repository.update(channel=channel, update_data=update_dict)

        return ChannelConfigResponse.model_validate(updated).model_dump(mode="json")

    def delete_channel(
        self,
        channel_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> bool:
        """Verifies ownership before deleting a channel."""
        channel = self.repository.get_by_id(channel_id=channel_id)
        if not channel or channel.project_id != project_id:
            return False

        return self.repository.delete(channel_id=channel_id)

    def delete_all_channels_by_project_ids(self, project_ids: List[uuid.UUID]) -> bool:
        """Delete all channel config for the specific project."""
        return self.repository.delete_by_project_ids(project_ids)
