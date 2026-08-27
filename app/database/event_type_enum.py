import enum


class EventTypeEnum(str, enum.Enum):
    SPRINT_STARTED = "sprint.started"
    SPRINT_COMPLETED = "sprint.completed"
    TICKET_ASSIGNED = "ticket.assigned"
    COMMENT_MENTIONED = "comment.mentioned"
    TEAM_MEMBER_ADDED = "team.member_added"
    PROJECT_MEMBER_ADDED = "project.member_added"
