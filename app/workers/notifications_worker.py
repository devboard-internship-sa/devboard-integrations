from typing import Any, Dict

from app.config.logging import logger
from app.config.settings import settings
from app.database.connection import db_session
from app.database.repositories.notification_repository import NotificationRepository
from app.infrastructure.redis_client import RedisService
from app.workers.base_redis_stream_worker import BaseRedisStreamWorker


class NotificationtWorker(BaseRedisStreamWorker):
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
        """Processes a stream entry and persists an in-app notification record."""
        try:
            event_id, project_id, event_type, payload = self._extract_and_validate(
                raw_data
            )

            raw_user_id = (
                payload.get("user_id")
                or raw_data.get("actor_id")
                or raw_data.get("user_id")
            )
            user_id = self._parse_uuid(raw_user_id)

            # Validate mandatory notification fields
            if not event_type or not user_id:
                logger.warning(
                    f"Skipping notification for message {message_id}: missing event_type or valid user_id"
                )

                self.redis_service.ack(stream_name, group_name, message_id)
                return

            # Construct title & body from payload or fallbacks
            title = (
                payload.get("title")
                or f"Notification: {event_type.replace('_', ' ').title()}"
            )
            body = payload.get("body") or payload.get("message")

            db = db_session()
            try:
                notification_repo = NotificationRepository(db=db)
                notification = notification_repo.create(
                    user_id=user_id,
                    event_type=event_type,
                    title=title,
                    body=body,
                    data=payload,
                )
                logger.info(
                    f"Created notification {notification.id} for user {user_id} (event: {event_type})"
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
        settings.REDIS_URL, decode_responses=True
    )
    redis_client = redis.Redis(connection_pool=redis_pool)
    redis_service = RedisService(redis_client=redis_client)

    worker = NotificationtWorker(redis_service=redis_service)

    logger.info("Starting Integrations Worker CLI...")
    try:
        worker.run()
    except KeyboardInterrupt:
        worker.stop()
        print("\nIntegrations worker stopped.")
