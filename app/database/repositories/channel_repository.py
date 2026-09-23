import uuid
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import delete, func, or_, select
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
            if hasattr(channel, field):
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

    def delete_by_project_ids(self, project_ids: List[uuid.UUID]) -> int:
        """Bulk delete channels belonging to any of the provided project IDs."""
        if not project_ids:
            return 0
        query = delete(ChannelConfig).where(ChannelConfig.project_id.in_(project_ids))
        result = self.db.execute(query)
        self.db.commit()
        return result.rowcount

    def list_by_project(
        self,
        project_id: uuid.UUID | str,
        is_active: Optional[bool] = None,
        event_type: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[ChannelConfig], int]:
        """
        Lists paginated channels configured for a project. If event_type is provided, matches
        channels subscribed to that event or channels with no filter.
        """
        queryset = select(ChannelConfig).where(ChannelConfig.project_id == project_id)

        if is_active is not None:
            queryset = queryset.where(ChannelConfig.is_active.is_(is_active))

        if event_type:
            queryset = queryset.where(
                or_(
                    ChannelConfig.events == [],
                    ChannelConfig.events.contains([event_type]),
                )
            )

        total = self.db.execute(
            select(func.count()).select_from(queryset.subquery())
        ).scalar_one()

        channels = self.db.execute(queryset.limit(limit).offset(offset)).scalars().all()
        return list(channels), total
