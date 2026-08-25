import uuid
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

from app.database.models import EventSourceEnum


class EventIngestRequest(BaseModel):
    event_type: str = Field(..., min_length=6, max_length=100)
    project_id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    source: EventSourceEnum = Field(default=EventSourceEnum.CORE)
    data: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        from_attributes = True


class EventIngestResponse(BaseModel):
    status: str
    stream_id: str
    id: uuid.UUID


class StreamEventPayload(BaseModel):
    id: uuid.UUID
    event_type: str
    project_id: uuid.UUID
    actor_id: Optional[uuid.UUID] = None
    source: EventSourceEnum = EventSourceEnum.CORE
    data: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        from_attributes = True
