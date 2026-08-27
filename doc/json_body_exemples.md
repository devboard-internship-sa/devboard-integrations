## 1. Sprint Started (Broadcast to team)

```text
{
    "event_type": "sprint.started",
    "project_id": "661e67d7-b6cc-49c5-85c4-5c269ca9962c",
    "user_id": "3a0e3df0-1caf-4c96-857e-89c7227af0be",
    "source": "core",
    "recipient_ids": [
        "3a0e3df0-1caf-4c96-857e-89c7227af0be",
        "d840f4ea-6cd9-47f3-abe9-4c37c54ab8e2"
    ],
    "payload": {
        "sprint_id": "sprint-24",
        "sprint_name": "Sprint 24 - Auth Refactor",
        "project_name": "Orion",
        "end_date": "2026-09-08T00:00:00Z",
        "title": "Sprint 14 Started",
        "body": "Alex started Sprint 14 in project Orion."
    }
}
```

## 2. Sprint Completed (Broadcast to team)

```text
{
    "event_type": "sprint.completed",
    "project_id": "661e67d7-b6cc-49c5-85c4-5c269ca9962c",
    "user_id": "3a0e3df0-1caf-4c96-857e-89c7227af0be",
    "source": "core",
    "recipient_ids": [
        "3a0e3df0-1caf-4c96-857e-89c7227af0be",
        "d840f4ea-6cd9-47f3-abe9-4c37c54ab8e2"
    ],
    "payload": {
        "sprint_id": "sprint-24",
        "sprint_name": "Sprint 24 - Auth Refactor",
        "project_name": "Orion",
        "title": "Sprint 14 Started",
        "body": "Alex finished Sprint 14 in project Orion."
    }
}
```

## 3. Ticket Assigned (Single recipient)

```text
{
    "event_type": "ticket.assigned",
    "project_id": "661e67d7-b6cc-49c5-85c4-5c269ca9962c",
    "user_id": "3a0e3df0-1caf-4c96-857e-89c7227af0be",
    "source": "core",
    "recipient_ids": [
        "d840f4ea-6cd9-47f3-abe9-4c37c54ab8e2"
    ],
    "payload": {
        "ticket_id": "DEV-102",
        "ticket_key": "OR-104",
        "ticket_title": "New Bug Ticket",
        "assigned_by": "john_doe",
        "assigned_to_user_id": "77777777-6666-5555-4444-333333333333",
        "assigned_to_name": "alex",
        "assigned_to_discord_id": "803511102246789140",
        "assigned_to_slack_id": "U04A8B9C2DE",
        "assigned_to_email": "sgrd.suport@gmail.com",
        "title": "Ticket Assigned",
        "body": "Alex assigned ticket OR-104 to you."
    }
}
```

## 4. Comment Mention (Multiple specific mentions)

```text
{
    "event_type": "comment.mentioned",
    "project_id": "661e67d7-b6cc-49c5-85c4-5c269ca9962c",
    "user_id": "3a0e3df0-1caf-4c96-857e-89c7227af0be",
    "source": "core",
    "recipient_ids": [
        "3a0e3df0-1caf-4c96-857e-89c7227af0be",
        "d840f4ea-6cd9-47f3-abe9-4c37c54ab8e2"
    ],
    "payload": {
        "ticket_id": "DEV-102",
        "ticket_key": "OR-104",
        "ticket_title": "New Bug Ticket",
        "comment_id": "cmt_555",
        "comment_content": "Can @john and @sarah review this?",
        "title": "New Mention in OR-104",
        "body": "Alex mentioned you in a comment on OR-104."
    }
}
```

## 5. Added to a Project (Single or multi-user invite)

```text
{
    "event_type": "project.member_added",
    "project_id": "661e67d7-b6cc-49c5-85c4-5c269ca9962c",
    "user_id": "3a0e3df0-1caf-4c96-857e-89c7227af0be",
    "source": "core",
    "recipient_ids": [
        "3a0e3df0-1caf-4c96-857e-89c7227af0be"
    ],
    "payload": {
        "project_name": "Orion",
        "role": "Contributor",
        "inviter_name": "Sarah Connor",
        "title": "Added to Project",
        "body": "Sarah invited you to join the Orion project as a Contributor."
    }
}
```

## 6. Added to a Team (Single or multi-user invite)

```text
{
    "event_type": "team.member_added",
    "user_id": "3a0e3df0-1caf-4c96-857e-89c7227af0be",
    "source": "core",
    "recipient_ids": [
        "3a0e3df0-1caf-4c96-857e-89c7227af0be"
    ],
    "payload": {
        "team_name": "Backend Core",
        "role": "Member",
        "inviter_name": "Sarah Connor",
        "title": "Welcome to Backend Core",
        "body": "Sarah added you to the Backend Core team."
    }
}
```

