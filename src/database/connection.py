# src/database.py
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from contextlib import contextmanager
from typing import Generator
import config
from .models import Base
import logging

# Set up logging
logger = logging.getLogger(__name__)

class DatabaseManager:
    """Manages SQLAlchemy database connections and sessions."""

    def __init__(self):
        self.engine = None
        self.SessionLocal = None
        self._setup_database()

    def _get_database_url(self) -> str:
        """Get database URL from config."""
        if config.USE_DB_URL and config.DB_URL:
            return config.DB_URL
        else:
            # Build URL from individual components
            user = config.USER
            password = config.PASSWORD
            host = config.HOST or 'localhost'
            port = config.PORT or 5432
            dbname = config.DBNAME

            if user and password:
                return f"postgresql://{user}:{password}@{host}:{port}/{dbname}"
            elif user:
                return f"postgresql://{user}@{host}:{port}/{dbname}"
            else:
                return f"postgresql://{host}:{port}/{dbname}"

    def _setup_database(self):
        """Initialize database engine and session factory."""
        database_url = self._get_database_url()

        # Create engine with connection pooling
        self.engine = create_engine(
            database_url,
            poolclass=QueuePool,
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,  # Validate connections before use
            pool_recycle=3600,   # Recycle connections every hour
            echo=False,  # Set to True for SQL query logging
        )

        # Create session factory
        self.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine
        )

        logger.info("Database engine and session factory initialized")

    def create_tables(self):
        """Create all tables defined in models."""
        try:
            Base.metadata.create_all(bind=self.engine)
            logger.info("Database tables created/verified successfully")
        except Exception as e:
            logger.error(f"Error creating database tables: {e}")
            raise

    def get_session(self) -> Session:
        """Get a new database session."""
        if self.SessionLocal is None:
            raise RuntimeError("Database not properly initialized. SessionLocal is None.")
        return self.SessionLocal()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """Provide a transactional scope around a series of operations."""
        session = self.get_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def test_connection(self) -> bool:
        """Test database connection."""
        try:
            with self.session_scope() as session:
                result = session.execute(text("SELECT 1"))
                result.fetchone()  # Ensure the query actually executes
            logger.info("Database connection test successful")
            return True
        except Exception as e:
            logger.error(f"Database connection test failed: {e}")
            return False

    def close(self):
        """Close database connections."""
        if self.engine:
            self.engine.dispose()
            logger.info("Database connections closed")

# Global database manager instance
db_manager = DatabaseManager()

# Convenience functions
def get_db_session() -> Session:
    """Get a new database session."""
    return db_manager.get_session()

@contextmanager
def db_session() -> Generator[Session, None, None]:
    """Context manager for database sessions."""
    with db_manager.session_scope() as session:
        yield session

def init_db():
    """Initialize database tables."""
    db_manager.create_tables()

def test_db_connection() -> bool:
    """Test database connection."""
    return db_manager.test_connection()

def close_db():
    """Close database connections."""
    db_manager.close()
