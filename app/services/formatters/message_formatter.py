import string
from datetime import date, datetime
from typing import Any, Dict, Optional


class MessageFormatter:
    def __init__(self, provider: str):
        is_slack = str(provider).lower() == "slack"
        self.key = "text" if is_slack else "content"
        self.all_ping = "<!channel>" if is_slack else "@everyone"
        self.b = "*" if is_slack else "**"

    def format_sprint_started(self, data: Dict[str, Any]) -> Dict[str, str]:
        sprint_name = data.get("sprint_name", "New Sprint")
        raw_end = data.get("end_date")

        try:
            if isinstance(raw_end, (datetime, date)):
                end_date = raw_end.strftime("%Y-%m-%d")
            elif raw_end:
                end_date = datetime.fromisoformat(
                    str(raw_end).replace("Z", "+00:00")
                ).strftime("%Y-%m-%d")
            else:
                end_date = "N/A"
        except (ValueError, TypeError):
            end_date = str(raw_end).split("T")[0]

        b = self.b

        return {
            self.key: (
                f"{self.all_ping} 🚀 {b}{string.capwords(sprint_name)} is live!{b} "
                f"Target end: {b}{end_date}{b}."
            )
        }

    def format_sprint_completed(self, data: Dict[str, Any]) -> Dict[str, str]:
        sprint_name = data.get("sprint_name", "Sprint")
        b = self.b

        return {
            self.key: (
                f"{self.all_ping} 🏁 That's a wrap on {b}{string.capwords(sprint_name)}{b}!\n"
                f"Great work, team!"
            )
        }

    def format_ticket_assigned(
        self, data: Dict[str, Any], user_id: Optional[str] = None
    ) -> Dict[str, str]:
        assigned_by = str(data.get("actor_name") or data.get("assigned_by", "System"))
        assignee_name = str(data.get("assigned_to_name", "Team member"))
        tickets = data.get("tickets") or []
        b = self.b

        mention = (
            f"<@{user_id}>" if user_id else f"{b}{string.capwords(assignee_name)}{b}"
        )
        actor_formatted = string.capwords(assigned_by)

        if len(tickets) > 1:
            keys_preview = ", ".join(
                f"{b}[{t.get('ticket_key', 'TICKET')}]{b}" for t in tickets[:5]
            )
            if len(tickets) > 5:
                keys_preview += f" and +{len(tickets) - 5} more"

            return {
                self.key: (
                    f"🎯 Heads up {mention} — {b}{actor_formatted}{b} just assigned {len(tickets)} tickets to you: {keys_preview}."
                )
            }

        if len(tickets) == 1:
            first_ticket = tickets[0]
            ticket_key = first_ticket.get("ticket_key", "TICKET")
            ticket_title = first_ticket.get("ticket_title", "Untitled Ticket")
        else:
            ticket_key = data.get("ticket_key") or data.get("ticket_id", "TICKET")
            ticket_title = data.get("ticket_title") or data.get("title", "Untitled Ticket")

        return {
            self.key: (
                f"🎯 Heads up {mention} — {b}{actor_formatted}{b} just assigned you to "
                f"{b}[{ticket_key}] {ticket_title}{b}."
            )
        }
