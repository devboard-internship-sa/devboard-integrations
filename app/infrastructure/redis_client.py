import json
from typing import Any, Dict, List, Optional

import redis
from redis.exceptions import ConnectionError, ResponseError, TimeoutError

from app.config.logging import logger


class RedisService:
    def __init__(self, redis_client: redis.Redis):
        self.redis_client = redis_client

    def add_to_stream(
        self, stream_name: str, payload: Dict[str, Any], maxlen: Optional[int] = 500000
    ) -> str:
        """
        Appends an event payload to a Redis Stream.
        Nested dicts/lists are converted to JSON strings.
        """

        serialized = {}
        for key, value in payload.items():
            if isinstance(value, (dict, list)):
                serialized[key] = json.dumps(value)
            elif value is None:
                serialized[key] = ""
            else:
                serialized[key] = str(value)

        return self.redis_client.xadd(
            name=stream_name, fields=serialized, maxlen=maxlen, approximate=False
        )

    def create_group(
        self, stream_name: str, group_name: str, start_id: str = "$"
    ) -> bool:
        """Creates a consumer group."""
        try:
            self.redis_client.xgroup_create(
                name=stream_name, groupname=group_name, id=start_id, mkstream=True
            )
            return True
        except ResponseError as e:
            if "BUSYGROUP" in str(e):
                return False
            raise e

    def ack(self, stream_name: str, group_name: str, message_id: str) -> int:
        """Acknowledges successful processing of an event."""
        return self.redis_client.xack(stream_name, group_name, message_id)

    def read_group(
        self,
        stream_name: str,
        group_name: str,
        consumer_name: str,
        count: int = 10,
        block_ms: int = 2000,
    ) -> List[tuple[str, Dict[str, Any]]]:
        """Reads new unconsumed messages ('>') assigned to this worker."""
        raw_entries = self.redis_client.xreadgroup(
            groupname=group_name,
            consumername=consumer_name,
            streams={stream_name: ">"},
            count=count,
            block=block_ms,
        )
        if not raw_entries:
            return []

        results = []

        for _, messages in raw_entries:
            for msg_id, fields in messages:
                parsed_fields = {}
                for k, v in fields.items():
                    try:
                        parsed_fields[k] = json.loads(v)
                    except (json.JSONDecodeError, TypeError):
                        parsed_fields[k] = v

                results.append((msg_id, parsed_fields))

        return results

    def autoclaim(
        self,
        stream_name: str,
        group_name: str,
        consumer_name: str,
        min_idle_ms: int = 60000,
        count: int = 10,
    ) -> List[tuple[str, Dict[str, Any]]]:
        """Reclaims un-ACKed messages from dead/crashed consumers idle > min_idle_ms."""
        try:
            _, messages, _ = self.redis_client.xautoclaim(
                name=stream_name,
                groupname=group_name,
                consumername=consumer_name,
                min_idle_time=min_idle_ms,
                start_id="0-0",
                count=count,
            )

            results = []

            for msg_id, fields in messages:
                if not fields:
                    continue

                parsed = {}
                for k, v in fields.items():
                    try:
                        parsed[k] = json.loads(v)
                    except (json.JSONDecodeError, TypeError):
                        parsed[k] = v
                results.append((msg_id, parsed))
            return results
        except (ConnectionError, TimeoutError):
            raise
        except Exception as err:
            logger.warning(f"XAUTOCLAIM failed for {stream_name}/{group_name}: {err}")
            return []
