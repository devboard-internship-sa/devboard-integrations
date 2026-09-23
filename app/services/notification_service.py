import uuid
from typing import Any, Dict, Optional

from app.database.repositories.notification_repository import (
    NotificationRepository,
)
from app.schemas.notification import (
    MarkAllReadResponse,
    NotificationResponse,
    PaginatedNotificationResponse,
    UnreadCountResponse,
)


class NotificationService:
    def __init__(self, repository: NotificationRepository):
        self.repository = repository

    def list_user_notifications(
        self,
        user_id: uuid.UUID,
        is_read: Optional[bool] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """Retrieves paginated notifications for the user."""
        notifications, total = self.repository.list_user_notifications(
            user_id=user_id, is_read=is_read, limit=limit, offset=offset
        )

        items = [
            NotificationResponse.model_validate(n).model_dump(mode="json")
            for n in notifications
        ]

        return PaginatedNotificationResponse(
            items=items, total=total, limit=limit, offset=offset
        ).model_dump(mode="json")

    def mark_notification_read(
        self, notification_id: uuid.UUID, user_id: uuid.UUID
    ) -> Optional[Dict[str, Any]]:
        """Marks an individual notification as read. Returns None if not found or
        unauthorized."""
        notification = self.repository.mark_read(
            notification_id=notification_id, user_id=user_id
        )
        if not notification:
            return None
        return NotificationResponse.model_validate(notification).model_dump(mode="json")

    def mark_all_notifications_read(self, user_id: uuid.UUID) -> Dict[str, Any]:
        """Marks all notifications as read in bulk for a user."""
        updated_count = self.repository.mark_all_read(user_id=user_id)
        return MarkAllReadResponse(updated_count=updated_count).model_dump(mode="json")

    def get_unread_count(self, user_id: uuid.UUID) -> Dict[str, Any]:
        """Fetches the total unread notifications count for badge counters."""
        unread_count = self.repository.count_unread_notifications(user_id=user_id)
        return UnreadCountResponse(unread_count=unread_count).model_dump(mode="json")

    def delete_notification(
        self, notification_id: uuid.UUID, user_id: uuid.UUID
    ) -> bool:
        """Deletes a notification. Returns False if not found or unauthorized."""
        return self.repository.delete(notification_id=notification_id, user_id=user_id)

    def delete_all_user_notifications(self, user_id: uuid.UUID) -> bool:
        """Deletes all notifications for the given user."""
        return self.repository.delete_all_by_user_id(user_id=user_id) > 0
