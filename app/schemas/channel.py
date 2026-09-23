import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.database.event_type_enum import ChannelEventTypeEnum
from app.database.models import ProviderEnum
from app.schemas.base import PaginatedResponse, PaginationQuery
from app.utils.sanitize_webhook_url import sanitize_webhook_url
from app.utils.validate_trusted_webhook_url import validate_trusted_webhook_url


class ChannelConfigBase(BaseModel):
    name: str = Field(..., min_length=6, max_length=255)
    provider: ProviderEnum = Field(default=ProviderEnum.DISCORD)
    webhook_url: Optional[str] = Field(default=None)
    config: Dict[str, Any] = Field(default_factory=dict)
    events: List[ChannelEventTypeEnum] = Field(default_factory=list)
    is_active: bool = Field(default=True)


class ChannelConfigCreate(ChannelConfigBase):
    team_id: Optional[uuid.UUID] = None

    @field_validator("webhook_url", mode="before")
    @classmethod
    def check_webhook_url(cls, v: Optional[str]) -> Optional[str]:
        return validate_trusted_webhook_url(v)


class ChannelConfigUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=6, max_length=255)
    provider: Optional[ProviderEnum] = None
    webhook_url: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    events: Optional[List[ChannelEventTypeEnum]] = None
    is_active: Optional[bool] = None

    @field_validator("webhook_url", mode="before")
    @classmethod
    def check_webhook_url(cls, v: Optional[str]) -> Optional[str]:
        return validate_trusted_webhook_url(v)


class ChannelConfigResponse(ChannelConfigBase):
    id: uuid.UUID
    project_id: uuid.UUID
    team_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_validator("webhook_url", mode="before")
    @classmethod
    def mask_webhook_url(cls, v: Optional[str]) -> Optional[str]:
        """Sanitizes/masks the sensitive token in the webhook URL for API responses."""
        return sanitize_webhook_url(v)

    @field_validator("config", mode="before")
    @classmethod
    def mask_config_values(cls, v: Any) -> Dict[str, Any]:
        """Replaces values with a boolean flag indicating presence."""
        if isinstance(v, dict):
            return {k: bool(val) for k, val in v.items()}
        return {}


class PaginatedChannelResponse(PaginatedResponse):
    items: List[ChannelConfigResponse]


class ChannelListQuery(PaginationQuery):
    is_active: Optional[bool] = None
