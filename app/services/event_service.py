import uuid
from typing import Any, Dict, List, Optional

from app.config.logging import logger
from app.database.event_type_enum import EventTypeEnum
from app.database.models import EventStatusEnum
from app.database.repositories.event_log_repository import (
    EventAuditLogRepository,
)
from app.infrastructure.redis_client import RedisService
from app.schemas.event import (
    EventIngestRequest,
    EventIngestResponse,
    LogsResponse,
    PaginatedLogsResponse,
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
        event_id = uuid.uuid4()
        is_audited = data.event_type in (
            EventTypeEnum.SPRINT_COMPLETED,
            EventTypeEnum.SPRINT_STARTED,
            EventTypeEnum.TICKET_ASSIGNED,
        )

        if is_audited:
            event_log = self.repository.create(
                event_type=data.event_type,
                project_id=data.project_id,
                actor_id=data.user_id,
                source=data.source,
                payload=data.payload,
                status=EventStatusEnum.QUEUED,
            )
            event_id = event_log.id

        stream_payload = StreamEventPayload(
            id=event_id,
            event_type=data.event_type,
            team_id=data.team_id,
            project_id=data.project_id,
            actor_id=data.user_id,
            recipient_ids=data.recipient_ids,
            source=data.source,
            payload=data.payload,
            occurred_at=data.occurred_at,
        ).model_dump(mode="json")

        try:
            stream_id = self.redis_service.add_to_stream(
                stream_name=stream_name, payload=stream_payload
            )
        except Exception as err:
            logger.warning(
                f"Failed to publish event {event_id} to stream '{stream_name}': {err}"
            )

            if is_audited:
                self.update_log_status(
                    log_id=event_id,
                    status=EventStatusEnum.FAILED,
                    error_message=f"Redis publishing error: {str(err)}",
                )
            raise err

        return EventIngestResponse(
            status=(
                EventStatusEnum.QUEUED.value
                if is_audited
                else EventStatusEnum.PROCESSED.value
            ),
            stream_id=stream_id,
            id=event_id,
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
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        if isinstance(project_id, str):
            project_id = uuid.UUID(project_id.strip()) if project_id.strip() else None

        if isinstance(event_type, str):
            event_type = event_type.strip() or None

        logs, total = self.repository.list_filtered_logs(
            project_id=project_id, event_type=event_type, limit=limit, offset=offset
        )

        items = [
            LogsResponse.model_validate(log).model_dump(mode="json") for log in logs
        ]

        return PaginatedLogsResponse(
            items=items, total=total, limit=limit, offset=offset
        ).model_dump(mode="json")

    def update_log_status(
        self,
        log_id: uuid.UUID,
        status: EventStatusEnum,
        error_message: Optional[str] = None,
    ) -> None:
        """Updates log status and error message"""
        self.repository.update_status(
            log_id=log_id, status=status, error_message=error_message
        )
