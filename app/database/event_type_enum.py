import enum


class EventTypeEnum(str, enum.Enum):
    SPRINT_STARTED = "sprint.started"
    SPRINT_COMPLETED = "sprint.completed"
    TICKET_ASSIGNED = "ticket.assigned"
