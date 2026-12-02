from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.config import settings
import logging

logger = logging.getLogger("CyberShield")

Base = declarative_base()

def _init_engine_and_session():
    db_url = settings.DATABASE_URL
    if db_url.startswith("sqlite"):
        kwargs = {"connect_args": {"check_same_thread": False}}
        if ":memory:" in db_url:
            kwargs["poolclass"] = StaticPool
        eng = create_engine(db_url, **kwargs)
        return eng, sessionmaker(autocommit=False, autoflush=False, bind=eng)
    
    # Try connecting with short timeout to detect offline MySQL immediately
    try:
        connect_args = {"connect_timeout": 2} if "mysql" in db_url else {}
        eng = create_engine(db_url, connect_args=connect_args)
        with eng.connect() as conn:
            pass
        return eng, sessionmaker(autocommit=False, autoflush=False, bind=eng)
    except Exception as e:
        logger.warning(f"Primary database ({db_url}) unreachable: {e}. Falling back to SQLite.")
        fallback_url = "sqlite:///./cybershield_fallback.db"
        eng = create_engine(fallback_url, connect_args={"check_same_thread": False})
        return eng, sessionmaker(autocommit=False, autoflush=False, bind=eng)

engine, SessionLocal = _init_engine_and_session()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
