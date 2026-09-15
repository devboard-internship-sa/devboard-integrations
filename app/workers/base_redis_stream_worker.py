import json
import time
import uuid
from abc import abstractmethod
from typing import Any, Dict

from redis.exceptions import ConnectionError, RedisError, TimeoutError

from app.config.logging import logger
from app.database.connection import db_session
from app.database.models.event_audit_log import EventStatusEnum
from app.database.repositories.event_log_repository import EventAuditLogRepository
from app.infrastructure.redis_client import RedisService


class BaseRedisStreamWorker:
    def __init__(self, redis_service: RedisService):
        self.redis_service = redis_service
        self.is_running = False

    def _ensure_group_exists(self, stream_name: str, group_name: str) -> bool:
        """Attempts to initialize consumer group, retrying on connection drops."""
        while self.is_running:
            try:
                self.redis_service.create_group(
                    stream_name=stream_name, group_name=group_name
                )
                return True
            except (ConnectionError, TimeoutError) as err:
                logger.warning(
                    f"Unable to connect to Redis to create group '{group_name}': {err}. Retrying in 5s..."
                )
                time.sleep(5.0)
            except RedisError as err:
                logger.error(
                    f"Non-recoverable error initializing consumer group '{group_name}': {err}",
                    exc_info=True,
                )
                self.is_running = False
                raise
        return False

    def run(
        self,
        stream_name: str,
        group_name: str,
        consumer_name: str,
    ):
        """Starts the infinite consumer loop."""
        self.is_running = True
        logger.info(
            f"Worker started. Listening to stream '{stream_name}' as group '{group_name}'..."
        )

        if not self._ensure_group_exists(stream_name, group_name):
            return

        while self.is_running:
            try:
                # Recover stale messages from crashed workers (idle > 60s)
                stale_messages = self.redis_service.autoclaim(
                    stream_name=stream_name,
                    group_name=group_name,
                    consumer_name=consumer_name,
                    min_idle_ms=60000,
                    count=10,
                )

                for message_id, raw_data in stale_messages:
                    logger.info(f"Processing reclaimed stale message {message_id}")
                    self._process_message(stream_name, group_name, message_id, raw_data)

                # Read new unconsumed messages from the stream
                messages = self.redis_service.read_group(
                    stream_name=stream_name,
                    group_name=group_name,
                    consumer_name=consumer_name,
                )

                if not messages:
                    continue

                for message_id, raw_data in messages:
                    self._process_message(stream_name, group_name, message_id, raw_data)

            except (ConnectionError, TimeoutError) as err:
                logger.error(
                    f"Redis connection error in worker loop: {err}. Retrying in 5s..."
                )
                time.sleep(5.0)
            except Exception as err:
                logger.error(f"Error in sync consumer loop: {err}", exc_info=True)
                time.sleep(1.0)

    @abstractmethod
    def _process_message(
        self,
        stream_name: str,
        group_name: str,
        message_id: str,
        raw_data: Dict[str, Any],
    ):
        """Must be implemented by subclasses unless a handler is passed to run()."""
        raise NotImplementedError

    def stop(self):
        """Signal the worker loop to stop."""
        self.is_running = False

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
        raw_project_id = raw_data.get("project_id")
        project_id = self._parse_uuid(raw_project_id) if raw_project_id else None

        event_type = raw_data.get("event_type")

        payload = raw_data.get("payload") or {}
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except Exception:
                payload = {}

        return event_id, project_id, event_type, payload
