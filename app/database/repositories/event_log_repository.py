import uuid
from typing import Any, Dict, Optional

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
