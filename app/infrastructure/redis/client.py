import json
from typing import Any, Dict, Optional

import redis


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

    def read_single_message(
        self, stream_name: str, message_id: str
    ) -> Optional[Dict[str, Any]]:
        """Fetches a specific message by its stream ID."""
        results = self.redis_client.xrange(
            name=stream_name, min=message_id, max=message_id, count=1
        )

        if not results:
            return None

        msg_id, fields = results[0]
        return {"id": msg_id, "data": fields}
