import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Notification


class NotificationRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, notification_id: uuid.UUID) -> Notification | None:
        """Fetch a notification by its primary key ID."""
        result = (
            self.db.execute(
                select(Notification).where(Notification.id == notification_id)
            )
            .scalars()
            .first()
        )
        return result

    def create(
        self,
        user_id: uuid.UUID,
        event_type: str,
        title: str,
        body: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> Notification:
        """Create and persist a new notification record."""
        notification = Notification(
            user_id=user_id,
            event_type=event_type,
            title=title,
            body=body,
            data=data or {},
        )
        self.db.add(notification)
        self.db.commit()
        self.db.refresh(notification)
        return notification

    def create_many(
        self,
        user_ids: List[uuid.UUID],
        event_type: str,
        title: str,
        body: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> List[Notification]:
        """Bulk insert notifications for multiple recipients in a single transaction."""
        if not user_ids:
            return []

        notifications = [
            Notification(
                user_id=uid,
                event_type=event_type,
                title=title,
                body=body,
                data=data or {},
            )
            for uid in user_ids
        ]

        self.db.add_all(notifications)
        self.db.commit()
        return notifications
