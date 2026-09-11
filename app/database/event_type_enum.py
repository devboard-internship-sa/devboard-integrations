import enum


class EventTypeEnum(str, enum.Enum):
    # --- Sprint Events ---
    SPRINT_CREATED = "sprint.created"
    SPRINT_DELETED = "sprint.deleted"
    SPRINT_STARTED = "sprint.started"
    SPRINT_COMPLETED = "sprint.completed"

    # --- Ticket Events ---
    TICKET_CREATED = "ticket.created"
    TICKET_DELETED = "ticket.deleted"
    TICKET_ASSIGNED = "ticket.assigned"
    TICKET_UPDATED = "ticket.updated"
    TICKET_BULK_UPDATED = "ticket.bulk_updated"

    # --- Comment Events ---
    COMMENT_CREATED = "comment.created"
    COMMENT_MENTIONED = "comment.mentioned"

    # --- Label Events ---
    LABEL_ADDED = "label.added"
    LABEL_REMOVED = "label.removed"

    # --- Team Events ---
    TEAM_MEMBER_ADDED = "team.member_added"

    # --- Project Events ---
    PROJECT_MEMBER_ADDED = "project.member_added"

    # --- Third-Party Integrations ---
    GITHUB_PUSH = "github.push"
    GITHUB_PULL_REQUEST = "github.pull_request"
    GITLAB_PUSH = "gitlab.push"
    GITLAB_MERGE_REQUEST = "gitlab.merge_request"


class ChannelEventTypeEnum(str, enum.Enum):
    """Event types supported for Slack and Discord channel notifications."""

    SPRINT_STARTED = "sprint.started"
    SPRINT_COMPLETED = "sprint.completed"
    TICKET_ASSIGNED = "ticket.assigned"
