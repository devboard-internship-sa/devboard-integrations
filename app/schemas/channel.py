import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.database.models import ProviderEnum


class ChannelConfigBase(BaseModel):
    name: str = Field(..., min_length=6, max_length=255)
    provider: ProviderEnum = Field(default=ProviderEnum.DISCORD)
    webhook_url: Optional[str] = Field(default=None)
    config: Dict[str, Any] = Field(default_factory=dict)
    events: List[str] = Field(default_factory=list)
    is_active: bool = Field(default=True)


class ChannelConfigCreate(ChannelConfigBase):
    project_id: uuid.UUID
    team_id: Optional[uuid.UUID] = None


class ChannelConfigUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    provider: Optional[ProviderEnum] = None
    webhook_url: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    events: Optional[List[str]] = None
    is_active: Optional[bool] = None


class ChannelConfigResponse(ChannelConfigBase):
    id: uuid.UUID
    project_id: uuid.UUID
    team_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
