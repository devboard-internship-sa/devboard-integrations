import json
import time
from typing import Any, Dict

from redis import RedisError

from app.config.logging import logger
from app.config.settings import settings
from app.database.connection import db_session
from app.database.repositories.channel_repository import ChannelConfigRepository
from app.infrastructure.redis_client import RedisService
from app.services.dispatchers.http_dispatcher import NotificationDispatcher


class EventWorker:
    def __init__(self, redis_service: RedisService):
        self.redis_service = redis_service
        self.dispatcher = NotificationDispatcher()
        self.is_running = False

    def run(self):
        """Starts the infinite consumer loop."""
        STREAM_NAME = settings.STREAM_EVENTS_CORE
        GROUP_NAME = settings.GROUP_NAME
        CONSUMER_NAME = settings.CONSUMER_NAME

        self.is_running = True
        logger.info(
            f"Worker started. Listening to stream '{STREAM_NAME}' as group '{GROUP_NAME}'..."
        )

        try:
            self.redis_service.create_group(
                stream_name=STREAM_NAME, group_name=GROUP_NAME
            )
        except RedisError as err:
            logger.warning(
                f"Error initializing consumer group '{GROUP_NAME}' on stream"
                f" '{STREAM_NAME}': {err}",
                exc_info=True,
            )
            self.is_running = False
            raise

        while self.is_running:
            try:
                # Recover stale messages from crashed workers (idle > 60s)
                stale_messages = self.redis_service.autoclaim(
                    stream_name=STREAM_NAME,
                    group_name=GROUP_NAME,
                    consumer_name=CONSUMER_NAME,
                    min_idle_ms=60000,
                    count=10,
                )

                for message_id, raw_data in stale_messages:
                    logger.info(f"Processing reclaimed stale message {message_id}")
                    self._process_message(STREAM_NAME, GROUP_NAME, message_id, raw_data)

                # Read new unconsumed messages from the stream
                messages = self.redis_service.read_group(
                    stream_name=STREAM_NAME,
                    group_name=GROUP_NAME,
                    consumer_name=CONSUMER_NAME,
                )

                if not messages:
                    continue

                for message_id, raw_data in messages:
                    self._process_message(STREAM_NAME, GROUP_NAME, message_id, raw_data)

            except Exception as err:
                logger.error(f"Error in sync consumer loop: {err}", exc_info=True)
                time.sleep(1.0)

    def _process_message(
        self,
        stream_name: str,
        group_name: str,
        message_id: str,
        raw_data: Dict[str, Any],
    ):
        """Processes a single stream entry, queries DB, and dispatches."""
        try:
            event_type = raw_data.get("event_type")
            project_id = raw_data.get("project_id")
            payload = raw_data.get("payload") or {}

            if isinstance(payload, str):
                try:
                    payload = json.loads(payload)
                except Exception:
                    payload = {}

            if not event_type or not project_id:
                logger.warning(
                    f"Skipping malformed message (ID: {message_id}): missing event_type or project_id"
                )
                self.redis_service.ack(stream_name, group_name, message_id)
                return

            db = db_session()
            try:
                channel_repo = ChannelConfigRepository(db=db)
                target_channels = channel_repo.list_by_project(
                    project_id=project_id,
                    is_active=True,
                    event_type=event_type,
                )

                if target_channels:
                    logger.info(
                        f"Dispatching '{event_type}' for project {project_id} to {len(target_channels)} channel(s)."
                    )

                    for channel in target_channels:
                        self.dispatcher.dispatch(
                            channel=channel,
                            event_type=event_type,
                            event_data=payload,
                        )

                else:
                    logger.info(
                        f"No active channels subscribed to '{event_type}' for project {project_id}."
                    )
            finally:
                db_session.remove()

            self.redis_service.ack(stream_name, group_name, message_id)

        except Exception as err:
            logger.error(f"Error processing message {message_id}: {err}", exc_info=True)

    def stop(self):
        """Signal the worker loop to stop."""
        self.is_running = False


if __name__ == "__main__":
    import redis

    redis_pool = redis.ConnectionPool.from_url(
        settings.REDIS_URL, decode_responses=True
    )
    redis_client = redis.Redis(connection_pool=redis_pool)
    redis_service = RedisService(redis_client=redis_client)

    worker = EventWorker(redis_service=redis_service)

    logger.info("Starting Integrations Worker CLI...")
    try:
        worker.run()
    except KeyboardInterrupt:
        worker.stop()
        print("\nIntegrations worker stopped.")
