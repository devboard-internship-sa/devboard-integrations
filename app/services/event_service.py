from typing import Any, Dict

from app.database.models import EventStatusEnum
from app.database.repositories.event_log_repository import (
    EventAuditLogRepository,
)
from app.infrastructure.redis.client import RedisService
from app.schemas.event import (
    EventIngestRequest,
    EventIngestResponse,
    StreamEventPayload,
)


class EventAuditLogService:
    def __init__(
        self, repository: EventAuditLogRepository, redis_service: RedisService
    ):
        self.repository = repository
        self.redis_service = redis_service

    def ingest_event(
        self, raw_data: Dict[str, Any], stream_name: str
    ) -> Dict[str, Any]:
        """Validate data, register event log and insert the data in the stream."""

        data = EventIngestRequest.model_validate(raw_data)

        event_log = self.repository.create(
            event_type=data.event_type,
            project_id=data.project_id,
            actor_id=data.user_id,
            source=data.source,
            payload=data.data,
            status=EventStatusEnum.QUEUED,
        )

        stream_payload = StreamEventPayload(
            id=event_log.id,
            event_type=data.event_type,
            project_id=data.project_id,
            actor_id=data.user_id,
            source=data.source,
            data=data.data,
        ).model_dump(mode="json")

        stream_id = self.redis_service.add_to_stream(
            stream_name=stream_name, payload=stream_payload
        )

        return EventIngestResponse(
            status=EventStatusEnum.QUEUED.value,
            stream_id=stream_id,
            id=event_log.id,
        ).model_dump(mode="json")
