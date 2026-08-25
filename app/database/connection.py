from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, scoped_session, sessionmaker

from app.config.settings import settings

engine = create_engine(
    settings.DATABASE_URL, pool_pre_ping=True, echo=settings.SQL_ECHO
)
db_session = scoped_session(
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
)


class Base(DeclarativeBase):
    pass


Base.query = db_session.query_property()


def get_db():
    db = db_session()
    try:
        yield db
    finally:
        db.close()


def get_db_session():
    return db_session()
