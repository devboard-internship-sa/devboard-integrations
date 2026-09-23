import uuid
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.database.models import EventAuditLog, EventSourceEnum, EventStatusEnum


class EventAuditLogRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        event_type: str,
        project_id: uuid.UUID,
        payload: Dict[str, Any],
        actor_id: Optional[uuid.UUID] = None,
        source: EventSourceEnum = EventSourceEnum.CORE,
        status: EventStatusEnum = EventStatusEnum.QUEUED,
    ) -> EventAuditLog:
        event_log = EventAuditLog(
            event_type=event_type,
            project_id=project_id,
            actor_id=actor_id,
            source=source,
            payload=payload,
            status=status,
        )

        self.db.add(event_log)
        self.db.commit()
        self.db.refresh(event_log)
        return event_log

    def get_by_id(self, log_id: uuid.UUID) -> EventAuditLog | None:
        result = (
            self.db.execute(select(EventAuditLog).where(EventAuditLog.id == log_id))
            .scalars()
            .first()
        )
        return result

    def list_filtered_logs(
        self,
        project_id: Optional[uuid.UUID] = None,
        event_type: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[EventAuditLog], int]:
        """Lists paginated event logs filtered by project and/or event_type."""
        queryset = select(EventAuditLog).order_by(desc(EventAuditLog.created_at))

        if project_id is not None:
            queryset = queryset.where(EventAuditLog.project_id == project_id)

        if event_type is not None:
            queryset = queryset.where(EventAuditLog.event_type == event_type)

        total = self.db.execute(
            select(func.count()).select_from(queryset.subquery())
        ).scalar_one()

        logs = self.db.execute(queryset.limit(limit).offset(offset)).scalars().all()
        return list(logs), total

    def update_status(
        self,
        log_id: uuid.UUID,
        status: EventStatusEnum,
        error_message: Optional[str] = None,
    ) -> Optional[EventAuditLog]:
        """Updates the status and optional error message of an audit log entry."""
        log = self.get_by_id(log_id=log_id)
        if not log:
            return None

        log.status = status
        if error_message and hasattr(log, "error_message"):
            log.error_message = error_message

        self.db.commit()
        self.db.refresh(log)
        return log
