import uuid
from typing import Any, Dict, List, Optional

from app.database.models import EventStatusEnum
from app.database.repositories.event_log_repository import (
    EventAuditLogRepository,
)
from app.infrastructure.redis.client import RedisService
from app.schemas.event import (
    EventIngestRequest,
    EventIngestResponse,
    LogsResponse,
    StreamEventPayload,
)


class EventAuditLogService:
    def __init__(
        self,
        repository: EventAuditLogRepository,
        redis_service: Optional[RedisService] = None,
    ):
        self.repository = repository
        self.redis_service = redis_service

    def ingest_event(
        self, raw_data: Dict[str, Any], stream_name: str
    ) -> Dict[str, Any]:
        """Validate data, register event log and insert the data in the stream."""
        if not self.redis_service:
            raise RuntimeError("RedisService must be provided to ingest events.")

        data = EventIngestRequest.model_validate(raw_data)

        event_log = self.repository.create(
            event_type=data.event_type,
            project_id=data.project_id,
            actor_id=data.user_id,
            source=data.source,
            payload=data.payload,
            status=EventStatusEnum.QUEUED,
        )

        stream_payload = StreamEventPayload(
            id=event_log.id,
            event_type=data.event_type,
            project_id=data.project_id,
            actor_id=data.user_id,
            source=data.source,
            payload=data.payload,
        ).model_dump(mode="json")

        stream_id = self.redis_service.add_to_stream(
            stream_name=stream_name, payload=stream_payload
        )

        return EventIngestResponse(
            status=EventStatusEnum.QUEUED.value,
            stream_id=stream_id,
            id=event_log.id,
        ).model_dump(mode="json")

    def get_log(self, log_id: uuid.UUID) -> Optional[Dict[str, Any]]:
        """Fetch a log by ID and return serialized response."""
        log = self.repository.get_by_id(log_id=log_id)
        if not log:
            return None

        return LogsResponse.model_validate(log).model_dump(mode="json")

    def list_filtered_logs(
        self,
        project_id: Optional[str | uuid.UUID] = None,
        event_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if isinstance(project_id, str):
            project_id = uuid.UUID(project_id.strip()) if project_id.strip() else None

        if isinstance(event_type, str):
            event_type = event_type.strip() or None

        logs = self.repository.list_filtered_logs(
            project_id=project_id, event_type=event_type
        )

        return [
            LogsResponse.model_validate(log).model_dump(mode="json") for log in logs
        ]
