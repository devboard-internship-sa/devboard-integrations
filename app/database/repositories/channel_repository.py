import uuid
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import ChannelConfig


class ChannelConfigRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, channel_id: uuid.UUID) -> ChannelConfig | None:
        result = (
            self.db.execute(select(ChannelConfig).where(ChannelConfig.id == channel_id))
            .scalars()
            .first()
        )

        return result

    def create(self, channel: ChannelConfig) -> ChannelConfig:
        self.db.add(channel)
        self.db.commit()
        self.db.refresh(channel)
        return channel

    def update(
        self, channel: ChannelConfig, update_data: Dict[str, Any]
    ) -> ChannelConfig:
        """Applies field updates to an existing channel instance."""
        for field, value in update_data.items():
            if hasattr(channel, field) and value is not None:
                setattr(channel, field, value)

        self.db.commit()
        self.db.refresh(channel)
        return channel

    def delete(self, channel_id: uuid.UUID) -> bool:
        channel = self.get_by_id(channel_id=channel_id)
        if not channel:
            return False

        self.db.delete(channel)
        self.db.commit()
        return True

    def list_by_project(
        self, project_id: uuid.UUID | str, is_active: bool = True
    ) -> List[ChannelConfig]:
        """Lists channels configured for a project."""
        channels = (
            self.db.execute(
                select(ChannelConfig).where(
                    ChannelConfig.project_id == project_id,
                    ChannelConfig.is_active.is_(is_active),
                )
            )
            .scalars()
            .all()
        )

        return list(channels)
