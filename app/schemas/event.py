import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.database.event_type_enum import EventTypeEnum
from app.database.models import EventSourceEnum, EventStatusEnum


class EventIngestRequest(BaseModel):
    event_type: EventTypeEnum = Field(..., min_length=6, max_length=100)
    project_id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    source: EventSourceEnum = Field(default=EventSourceEnum.CORE)
    payload: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class EventIngestResponse(BaseModel):
    status: EventStatusEnum
    stream_id: str
    id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)


class StreamEventPayload(BaseModel):
    id: uuid.UUID
    event_type: EventTypeEnum
    project_id: uuid.UUID
    actor_id: Optional[uuid.UUID] = None
    source: EventSourceEnum = EventSourceEnum.CORE
    payload: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class LogsResponse(StreamEventPayload):
    status: EventStatusEnum
    error_message: Optional[str] = None
    created_at: datetime
