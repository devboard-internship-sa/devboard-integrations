from typing import Any, Dict

from app.config.logging import logger
from app.config.settings import settings
from app.database.connection import db_session
from app.database.event_type_enum import EventTypeEnum
from app.database.models.event_audit_log import EventStatusEnum
from app.database.repositories.channel_repository import ChannelConfigRepository
from app.database.repositories.event_log_repository import EventAuditLogRepository
from app.infrastructure.redis_client import RedisService
from app.services.dispatchers.http_dispatcher import NotificationDispatcher
from app.workers.base_redis_stream_worker import BaseRedisStreamWorker


class EventWorker(BaseRedisStreamWorker):
    def __init__(self, redis_service: RedisService):
        super().__init__(redis_service=redis_service)
        self.dispatcher = NotificationDispatcher()

    def run(self):
        """Runs the worker using settings defaults."""
        super().run(
            stream_name=settings.STREAM_EVENTS_CORE,
            group_name=settings.INTEGRATIONS_GROUP_NAME,
            consumer_name=settings.CONSUMER_NAME,
        )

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

            # Ignore event types unsupported by this worker
            if event_type not in (
                EventTypeEnum.SPRINT_COMPLETED,
                EventTypeEnum.SPRINT_STARTED,
                EventTypeEnum.TICKET_ASSIGNED,
            ):
                logger.info(
                    f"Skipping event '{event_type}' (ID: {message_id}) - not handled by integrations worker."
                )

                if event_id:
                    self._update_log_status(
                        event_id,
                        EventStatusEnum.IGNORED,
                        "Not handled by integrations worker",
                    )
                self.redis_service.ack(stream_name, group_name, message_id)
                return

            # Validate missing mandatory fields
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
            should_ack = False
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
                        should_ack = True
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
                    should_ack = True

            finally:
                db_session.remove()

            if should_ack:
                self.redis_service.ack(stream_name, group_name, message_id)

        except Exception as err:
            logger.error(f"Error processing message {message_id}: {err}", exc_info=True)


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
