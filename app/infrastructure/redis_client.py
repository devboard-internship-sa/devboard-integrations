import json
from typing import Any, Dict, List, Optional

import redis
from redis.exceptions import ResponseError


class RedisService:
    def __init__(self, redis_client: redis.Redis):
        self.redis_client = redis_client

    def add_to_stream(
        self, stream_name: str, payload: Dict[str, Any], maxlen: Optional[int] = 100000
    ) -> str:
        """
        Appends an event payload to a Redis Stream.
        Nested dicts/lists are converted to JSON strings.
        """

        serialized = {}
        for key, value in payload.items():
            if isinstance(value, (dict, list)):
                serialized[key] = json.dumps(value)
            else:
                serialized[key] = str(value)

        return self.redis_client.xadd(
            name=stream_name, fields=serialized, maxlen=maxlen, approximate=True
        )

    def create_group(
        self, stream_name: str, group_name: str, start_id: str = "0"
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

    def xack(self, stream_name: str, group_name: str, message_id: str) -> int:
        """Acknowledges successful processing of an event."""
        return self.redis_client.xack(stream_name, group_name, message_id)

    def read_group(
        self,
        stream_name: str,
        group_name: str,
        consumer_name: str,
        count: int = 10,
        block_ms: int = 2000,
    ) -> List[Dict[str, Any]]:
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

                results.append({"id": msg_id, "data": parsed_fields})

        return results
