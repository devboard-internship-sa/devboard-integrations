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
                f"{self.all_ping} 🚀 {b}{sprint_name} is live!{b} "
                f"Target end: {b}{end_date}{b}."
            )
        }

    def format_sprint_completed(self, data: Dict[str, Any]) -> Dict[str, str]:
        sprint_name = data.get("sprint_name", "Sprint")
        b = self.b

        return {
            self.key: (
                f"{self.all_ping} 🏁 That's a wrap on {b}{sprint_name}{b}!\n"
                f"Great work, team!"
            )
        }

    def format_ticket_assigned(
        self, data: Dict[str, Any], user_id: Optional[str] = None
    ) -> Dict[str, str]:
        ticket_id = data.get("ticket_id", "TICKET")
        title = data.get("title", "Untitled Ticket")
        assigned_by = data.get("assigned_by", "System")
        assignee_name = data.get("assigned_to_name", "Team member")
        b = self.b

        mention = f"<@{user_id}>" if user_id else f"{b}{assignee_name}{b}"

        return {
            self.key: (
                f"🎯 Heads up {mention} — {b}{assigned_by}{b} just assigned you to "
                f"{b}[{ticket_id}] {title}{b}."
            )
        }
