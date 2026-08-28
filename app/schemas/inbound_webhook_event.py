import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class GitCommit(BaseModel):
    id: Optional[str] = None  # Commit SHA
    message: Optional[str] = None
    url: Optional[str] = None
    timestamp: Optional[datetime] = None

    model_config = ConfigDict(extra="ignore")


class GitWebhookResponse(BaseModel):
    status: str
    event_id: uuid.UUID
    tickets_detected: List[str]
    stream_id: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


# --- GitHub Models ---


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
    commits: List[GitCommit] = Field(default_factory=list)
    head_commit: Optional[GitCommit] = None
    repository: Optional[GitHubRepository] = None
    pull_request: Optional[GitHubPullRequest] = None

    model_config = ConfigDict(extra="ignore")


# --- GitLab Models ---


class GitLabProject(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    web_url: Optional[str] = None
    path_with_namespace: Optional[str] = None

    model_config = ConfigDict(extra="ignore")


class GitLabMergeRequestAttributes(BaseModel):
    id: Optional[int] = None
    iid: Optional[int] = None  # MR internal project number
    title: Optional[str] = None
    description: Optional[str] = None
    url: Optional[str] = None
    action: Optional[str] = None  # "open", "update", "close", "merge"

    model_config = ConfigDict(extra="ignore")


class GitLabWebhookPayload(BaseModel):
    object_kind: Optional[str] = None  # "push", "merge_request", etc.
    event_type: Optional[str] = None
    ref: Optional[str] = None
    commits: List[GitCommit] = Field(default_factory=list)
    project: Optional[GitLabProject] = None
    object_attributes: Optional[GitLabMergeRequestAttributes] = None

    model_config = ConfigDict(extra="ignore")
