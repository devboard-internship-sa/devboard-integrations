import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.database.event_type_enum import EventTypeEnum
from app.database.models import EventSourceEnum, EventStatusEnum
from app.schemas.base import PaginatedResponse, PaginationQuery


class EventIngestRequest(BaseModel):
    event_type: EventTypeEnum = Field(..., min_length=6, max_length=100)
    team_id: Optional[uuid.UUID] = None
    project_id: Optional[uuid.UUID] = None
    user_id: Optional[uuid.UUID] = Field(
        default=None,
        validation_alias=AliasChoices("user_id", "actor_id"),
    )
    recipient_ids: Optional[List[uuid.UUID]] = Field(default_factory=list)
    source: EventSourceEnum = Field(default=EventSourceEnum.CORE)
    payload: Dict[str, Any] = Field(default_factory=dict)
    occurred_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class EventIngestResponse(BaseModel):
    status: EventStatusEnum
    stream_id: str
    id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)


class StreamEventPayload(BaseModel):
    id: uuid.UUID
    event_type: EventTypeEnum
    team_id: Optional[uuid.UUID] = None
    project_id: Optional[uuid.UUID] = None
    actor_id: Optional[uuid.UUID] = None
    recipient_ids: Optional[List[uuid.UUID]] = Field(default_factory=list)
    source: EventSourceEnum = EventSourceEnum.CORE
    payload: Dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class LogsResponse(StreamEventPayload):
    status: str
    error_message: Optional[str] = None
    created_at: datetime


class LogListQuery(PaginationQuery):
    project_id: Optional[uuid.UUID] = None
    event_type: Optional[str] = None


class PaginatedLogsResponse(PaginatedResponse):
    items: List[LogsResponse]
