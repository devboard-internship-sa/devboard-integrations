import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import delete, func, select, update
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

    def user_has_notifications(self, user_id: uuid.UUID) -> bool:
        """Check if at least one notification exists for the user."""
        query = select(Notification.id).where(Notification.user_id == user_id).limit(1)
        return self.db.execute(query).first() is not None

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

    def list_user_notifications(
        self,
        user_id: uuid.UUID,
        is_read: Optional[bool] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[Notification], int]:
        """Retrieve paginated user notifications with optional is_read filtering."""
        query = select(Notification).where(Notification.user_id == user_id)

        if is_read is not None:
            query = query.where(Notification.is_read == is_read)

        query = query.order_by(Notification.created_at.desc())

        total = self.db.execute(
            select(func.count()).select_from(query.subquery())
        ).scalar_one()

        notifications = (
            self.db.execute(query.limit(limit).offset(offset)).scalars().all()
        )
        return list(notifications), total

    def delete(self, notification_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """Delete a notification"""
        notification = self.get_by_id(notification_id=notification_id)
        if not notification or notification.user_id != user_id:
            return False

        self.db.delete(notification)
        self.db.commit()
        return True

    def delete_all_by_user_id(self, user_id: uuid.UUID) -> int:
        """Bulk delete all notifications belonging to a specific user"""
        query = delete(Notification).where(Notification.user_id == user_id)
        result = self.db.execute(query)
        self.db.commit()
        return result.rowcount

    def mark_read(
        self, notification_id: uuid.UUID, user_id: uuid.UUID
    ) -> Optional[Notification]:
        """Mark a single notification as read and set read_at."""
        notification = self.get_by_id(notification_id=notification_id)
        if not notification or notification.user_id != user_id:
            return None

        if not notification.is_read:
            notification.is_read = True
            notification.read_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(notification)

        return notification

    def mark_all_read(self, user_id: uuid.UUID) -> int:
        """Bulk mark all unread notifications as read for a user."""
        query = (
            update(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
            .values(
                is_read=True,
                read_at=datetime.now(timezone.utc),
            )
        )
        result = self.db.execute(query)
        self.db.commit()
        return result.rowcount

    def count_unread_notifications(self, user_id: uuid.UUID) -> int:
        """Return the total count of unread notifications for a user."""
        query = select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        return self.db.execute(query).scalar_one()
