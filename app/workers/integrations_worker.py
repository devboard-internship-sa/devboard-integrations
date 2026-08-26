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
            event_id, project_id, event_type, payload = self._extract_and_validate(
                raw_data
            )

            # Validate missign mandatory fields
            if not event_type or not project_id:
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

            db = db_session()
            try:
                # Verify if a message was dispatched and not ack, so the worker doesn't duplicate the work
                log_repo = EventAuditLogRepository(db=db)
                if event_id:
                    existing_log = log_repo.get_by_id(event_id)
                    if existing_log and existing_log.status in (
                        EventStatusEnum.DISPATCHED,
                        EventStatusEnum.PROCESSED,
                    ):
                        logger.info(
                            f"Event {event_id} is already in state '{existing_log.status.value}'. ACKing duplicate."
                        )
                        self.redis_service.ack(stream_name, group_name, message_id)
                        return

                # Dispatch to channels & update status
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

    @staticmethod
    def _parse_uuid(val: Any) -> uuid.UUID | None:
        """Safely parses a value into a UUID, returning None on failure."""
        if not val:
            return None
        try:
            if isinstance(val, uuid.UUID):
                return val
            else:
                return uuid.UUID(str(val).strip())
        except (ValueError, TypeError, AttributeError):
            return None

    def _extract_and_validate(
        self, raw_data: Dict[str, Any]
    ) -> tuple[uuid.UUID | None, uuid.UUID | None, str | None, dict]:
        """Extracts and validates event data, returning (event_id, project_id, event_type, payload)."""
        event_id = self._parse_uuid(raw_data.get("id"))
        project_id = self._parse_uuid(raw_data.get("project_id"))
        event_type = raw_data.get("event_type")

        payload = raw_data.get("payload") or {}
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except Exception:
                payload = {}

        return event_id, project_id, event_type, payload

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
