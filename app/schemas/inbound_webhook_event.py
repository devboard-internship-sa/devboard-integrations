import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class GitHubCommit(BaseModel):
    id: Optional[str] = None  # Commit SHA
    message: Optional[str] = None
    url: Optional[str] = None
    timestamp: Optional[datetime] = None

    model_config = ConfigDict(extra="ignore")


class GitHubPullRequest(BaseModel):
    number: Optional[int] = None
    title: Optional[str] = None
    body: Optional[str] = None
    html_url: Optional[str] = None

    model_config = ConfigDict(extra="ignore")


class GitHubRepository(BaseModel):
    name: Optional[str] = None
    full_name: Optional[str] = None
    html_url: Optional[str] = None

    model_config = ConfigDict(extra="ignore")


class GitHubWebhookPayload(BaseModel):
    action: Optional[str] = None
    ref: Optional[str] = None
    commits: List[GitHubCommit] = Field(default_factory=list)
    head_commit: Optional[GitHubCommit] = None
    repository: Optional[GitHubRepository] = None
    pull_request: Optional[GitHubPullRequest] = None

    model_config = ConfigDict(extra="ignore")


class GitHubWebhookResponse(BaseModel):
    status: str
    event_id: uuid.UUID
    tickets_detected: List[str]
    stream_id: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
