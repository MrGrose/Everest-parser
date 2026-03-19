from contextlib import contextmanager
from typing import Iterator

from sqlalchemy.orm import Session

from src.database.engine import SessionLocal


@contextmanager
def db_session() -> Iterator[Session]:
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
