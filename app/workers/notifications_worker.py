import json
from typing import Any, Dict

from app.config.logging import logger
from app.config.settings import settings
from app.database.connection import db_session
from app.database.repositories.notification_repository import NotificationRepository
from app.infrastructure.redis_client import RedisService
from app.workers.base_redis_stream_worker import BaseRedisStreamWorker


class NotificationWorker(BaseRedisStreamWorker):
    def __init__(self, redis_service: RedisService):
        super().__init__(redis_service=redis_service)

    def run(self):
        """Runs the worker using settings defaults."""
        super().run(
            stream_name=settings.STREAM_EVENTS_CORE,
            group_name=settings.NOTIFICATIONS_GROUP_NAME,
            consumer_name=settings.CONSUMER_NAME,
        )

    def _process_message(
        self,
        stream_name: str,
        group_name: str,
        message_id: str,
        raw_data: Dict[str, Any],
    ):
        """Processes a stream entry and bulk-creates notification records for all recipients."""
        try:
            event_id, project_id, event_type, payload = self._extract_and_validate(
                raw_data
            )

            # Extract recipient IDs and exclude actor from receiving own notification
            raw_recipients = raw_data.get("recipient_ids") or payload.get(
                "recipient_ids"
            )
            if isinstance(raw_recipients, str):
                try:
                    raw_recipients = json.loads(raw_recipients)
                except Exception:
                    raw_recipients = []

            recipient_uuids = []
            if isinstance(raw_recipients, list) and raw_recipients:
                for item in raw_recipients:
                    parsed_id = self._parse_uuid(item)
                    if parsed_id and parsed_id not in recipient_uuids:
                        recipient_uuids.append(parsed_id)

            actor_id = self._parse_uuid(
                raw_data.get("actor_id") or raw_data.get("user_id")
            )
            if actor_id:
                recipient_uuids = [uid for uid in recipient_uuids if uid != actor_id]

            # Validate mandatory notification fields
            if not event_type or not recipient_uuids:
                logger.info(
                    f"Skipping notification for message `{event_type}` (ID: {message_id}) : missing event_type or valid recipient(s)"
                )
                self.redis_service.ack(stream_name, group_name, message_id)
                return

            title = (
                payload.get("title")
                or f"Notification: {event_type.replace('_', ' ').title()}"
            )
            body = payload.get("body")

            # Bulk insert records
            db = db_session()
            try:
                notification_repo = NotificationRepository(db=db)
                created_notifications = notification_repo.create_many(
                    user_ids=recipient_uuids,
                    event_type=event_type,
                    title=title[:255],
                    body=body,
                    data=payload,
                )
                logger.info(
                    f"Created {len(created_notifications)} notifications for event '{event_type}' (message ID: {message_id})"
                )
            finally:
                db_session.remove()

            self.redis_service.ack(stream_name, group_name, message_id)

        except Exception as err:
            logger.error(
                f"Error processing notification for message {message_id}: {err}",
                exc_info=True,
            )


if __name__ == "__main__":
    import redis

    redis_pool = redis.ConnectionPool.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        health_check_interval=30,
        retry_on_timeout=True,
        socket_connect_timeout=5.0,
    )
    redis_client = redis.Redis(connection_pool=redis_pool)
    redis_service = RedisService(redis_client=redis_client)

    worker = NotificationWorker(redis_service=redis_service)

    logger.info("Starting Notifications Worker CLI...")
    try:
        worker.run()
    except KeyboardInterrupt:
        worker.stop()
        print("\nNotifications worker stopped.")
