import json
from typing import Any, Dict, Optional

import redis

from app.config import settings


class RedisClient:
    _redis_pool = redis.ConnectionPool.from_url(
        settings.REDIS_URL, decode_responses=True
    )
    redis_client = redis.Redis(connection_pool=_redis_pool)

    @classmethod
    def add_to_stream(
        cls, stream_name: str, payload: Dict[str, Any], maxlen: Optional[int] = 100000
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

        message_id = cls.redis_client.xadd(
            name=stream_name, fields=serialized, maxlen=maxlen, approximate=True
        )
        return message_id

    @classmethod
    def read_single_message(
        cls, stream_name: str, message_id: str
    ) -> Optional[Dict[str, Any]]:
        """Fetches a specific message by its stream ID."""
        results = cls.redis_client.xrange(
            name=stream_name, min=message_id, max=message_id, count=1
        )

        if not results:
            return None

        msg_id, fields = results[0]
        return {"id": msg_id, "data": fields}
