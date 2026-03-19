from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.config.settings import settings

engine = create_engine(settings.database.url)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
