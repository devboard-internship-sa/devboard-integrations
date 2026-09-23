import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.database.models import WebhookProviderEnum
from app.schemas.base import PaginatedResponse


class InboundWebhookCreate(BaseModel):
    provider: WebhookProviderEnum = Field(default=WebhookProviderEnum.GITHUB)
    team_id: Optional[uuid.UUID] = None


class InboundWebhookUpdate(BaseModel):
    is_active: Optional[bool] = None
    regenerate_secret: bool = Field(default=False)


class InboundWebhookResponse(BaseModel):
    id: uuid.UUID
    team_id: Optional[uuid.UUID] = None
    project_id: uuid.UUID
    provider: WebhookProviderEnum
    is_active: bool
    created_at: datetime

    # Unmasked secret is returned only upon initial creation or explicit secret regeneration
    secret_token: Optional[str] = None
    webhook_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class PaginatedInboundWebhookResponse(PaginatedResponse):
    items: List[InboundWebhookResponse]
