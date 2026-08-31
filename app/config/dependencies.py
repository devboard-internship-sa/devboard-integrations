from typing import Type, TypeVar

from flask import current_app

from app.database.connection import get_db_session
from app.infrastructure.redis_client import RedisService

S = TypeVar("S")
R = TypeVar("R")


def get_service(service_cls: Type[S], repo_cls: Type[R], with_redis: bool = False) -> S:
    repo = repo_cls(db=get_db_session())
    if with_redis:
        return service_cls(
            repository=repo, redis_service=RedisService(current_app.redis_client)
        )
    return service_cls(repository=repo)
