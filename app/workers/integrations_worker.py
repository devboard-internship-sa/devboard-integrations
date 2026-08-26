import json
import time
import uuid
from typing import Any, Dict

from redis import RedisError

from app.config.logging import logger
from app.config.settings import settings
from app.database.connection import db_session
from app.database.models.event_audit_log import EventStatusEnum
from app.database.repositories.channel_repository import ChannelConfigRepository
from app.database.repositories.event_log_repository import EventAuditLogRepository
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
            # Parse event data
            raw_event_id = raw_data.get("id")
            event_id = None
            if raw_event_id:
                try:
                    if isinstance(raw_event_id, uuid.UUID):
                        event_id = raw_event_id
                    else:
                        event_id = uuid.UUID(str(raw_event_id).strip())
                except (ValueError, TypeError):
                    pass

            event_type = raw_data.get("event_type")
            raw_project_id = raw_data.get("project_id")
            payload = raw_data.get("payload") or {}

            if isinstance(payload, str):
                try:
                    payload = json.loads(payload)
                except Exception:
                    payload = {}

            # Validate missign mandatory fields
            if not event_type or not raw_project_id:
                logger.warning(
                    f"Skipping malformed message (ID: {message_id}): missing event_type or project_id"
                )

                if event_id:
                    self._update_log_status(
                        event_id,
                        EventStatusEnum.FAILED,
                        "Missing event_type or project_id",
                    )
                self.redis_service.ack(stream_name, group_name, message_id)
                return

            # Validate project_id UUID format
            try:
                if isinstance(raw_project_id, uuid.UUID):
                    project_id = raw_project_id
                else:
                    project_id = uuid.UUID(raw_project_id)
            except (ValueError, TypeError) as err:
                logger.warning(
                    f"Invalid UUID for project_id '{raw_project_id}' in message {message_id}: {err}"
                )
                if event_id:
                    self._update_log_status(
                        event_id,
                        EventStatusEnum.FAILED,
                        f"Invalid project_id UUID: {err}",
                    )
                self.redis_service.ack(stream_name, group_name, message_id)
                return

            # Dispatch to channels & update status
            db = db_session()
            try:
                channel_repo = ChannelConfigRepository(db=db)
                log_repo = EventAuditLogRepository(db=db)

                target_channels = channel_repo.list_by_project(
                    project_id=project_id,
                    is_active=True,
                    event_type=event_type,
                )

                if target_channels:
                    logger.info(
                        f"Dispatching '{event_type}' for project {project_id} to {len(target_channels)} channel(s)."
                    )

                    dispatch_failures = []
                    for channel in target_channels:
                        success = self.dispatcher.dispatch(
                            channel=channel,
                            event_type=event_type,
                            event_data=payload,
                        )
                        if not success:
                            dispatch_failures.append(
                                f"Failed delivery to channel {channel.id}"
                            )

                    if not dispatch_failures:
                        if event_id:
                            log_repo.update_status(
                                log_id=event_id,
                                status=EventStatusEnum.DISPATCHED,
                            )
                    else:
                        error_msg = "; ".join(dispatch_failures)
                        logger.error(
                            f"Dispatch failures for message {message_id}: {error_msg}"
                        )
                        if event_id:
                            log_repo.update_status(
                                log_id=event_id,
                                status=EventStatusEnum.FAILED,
                                error_message=error_msg,
                            )

                else:
                    logger.info(
                        f"No active channels subscribed to '{event_type}' for project {project_id}."
                    )
                    if event_id:
                        log_repo.update_status(
                            log_id=event_id,
                            status=EventStatusEnum.PROCESSED,
                        )

            finally:
                db_session.remove()

            self.redis_service.ack(stream_name, group_name, message_id)

        except Exception as err:
            logger.error(f"Error processing message {message_id}: {err}", exc_info=True)

    def _update_log_status(
        self,
        log_id: uuid.UUID,
        status: EventStatusEnum,
        error_message: str | None = None,
    ):
        """Helper to record failure/audit log status when validation fails early."""
        db = db_session()
        try:
            log_repo = EventAuditLogRepository(db=db)
            log_repo.update_status(
                log_id=log_id,
                status=status,
                error_message=error_message,
            )
        except Exception as err:
            logger.error(
                f"Failed to update audit log {log_id} status to {status}: {err}"
            )
        finally:
            db_session.remove()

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
