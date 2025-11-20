"""Database models and connection setup."""
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, JSON, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import OperationalError
from fastapi import HTTPException
from datetime import datetime
import logging
from src.configuration import settings

logger = logging.getLogger(__name__)

# Database URL - Cross-platform connection setup
import os
import platform

def _get_mysql_connection_config():
    """
    Get MySQL connection configuration based on the platform.
    Returns: (DATABASE_URL, connect_args, connection_type)
    """
    system = platform.system().lower()
    
    # Windows doesn't support Unix sockets, always use TCP
    if system == "windows":
        DATABASE_URL = f"mysql+pymysql://{settings.db_user}:{settings.db_password}@{settings.db_host}:{settings.db_port}/{settings.db_name}?charset=utf8mb4"
        connect_args = {"connect_timeout": 5}
        return DATABASE_URL, connect_args, "TCP"
    
    # Unix-like systems (Linux, macOS, etc.) - try socket first, fallback to TCP
    # Common socket file locations
    possible_sockets = [
        "/tmp/mysql.sock",  # macOS Homebrew default
        "/var/run/mysqld/mysqld.sock",  # Linux common location
        "/var/lib/mysql/mysql.sock",  # Linux alternative
        "/opt/homebrew/var/mysql/mysql.sock",  # macOS Homebrew alternative
    ]
    
    # Check for socket file
    mysql_socket = None
    for socket_path in possible_sockets:
        if os.path.exists(socket_path):
            mysql_socket = socket_path
            break
    
    if mysql_socket:
        # Use socket connection (works even in recovery mode)
        DATABASE_URL = f"mysql+pymysql://{settings.db_user}:{settings.db_password}@/{settings.db_name}?charset=utf8mb4"
        connect_args = {"unix_socket": mysql_socket}
        return DATABASE_URL, connect_args, f"Socket ({mysql_socket})"
    else:
        # Fallback to TCP connection
        DATABASE_URL = f"mysql+pymysql://{settings.db_user}:{settings.db_password}@{settings.db_host}:{settings.db_port}/{settings.db_name}?charset=utf8mb4"
        connect_args = {"connect_timeout": 5}
        return DATABASE_URL, connect_args, "TCP"

# Initialize connection configuration
DATABASE_URL, connect_args, connection_type = _get_mysql_connection_config()
logger.info(f"Platform: {platform.system()} | Using MySQL {connection_type} connection")

engine = create_engine(
    DATABASE_URL, 
    pool_pre_ping=True,
    pool_recycle=3600,
    connect_args=connect_args
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Track database availability
_db_available = None


class ForecastRequest(Base):
    """Model for logging forecast requests."""
    __tablename__ = "forecast_requests"
    
    id = Column(Integer, primary_key=True, index=True)
    request_text = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow().isoformat())
    status = Column(String(50), default="processing")
    response_json = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    processing_time_seconds = Column(Integer, nullable=True)


def check_db_connection(force_recheck=False):
    """Check if database connection is available."""
    global _db_available
    if _db_available is None or force_recheck:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
                conn.commit()
            _db_available = True
            logger.info("Database connection successful")
            logger.info(f"Database URL: {DATABASE_URL}")
            logger.info(f"Database connect args: {connect_args}")
        except Exception as e:
            _db_available = False
            logger.warning(f"Database connection check failed: {e}")
            # Reset so we can retry next time
            if force_recheck:
                _db_available = None
    return _db_available


def get_db_optional():
    """Get database session if available, otherwise return None."""
    if not check_db_connection():
        yield None
        return
    
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables."""
    global _db_available
    try:
        check_db_connection()
        if _db_available:
            Base.metadata.create_all(bind=engine)
            logger.info("Database tables initialized successfully")
        else:
            logger.warning(
                "Database is not available. Application will start without database functionality. "
                "Please ensure MySQL is running and accessible."
            )
    except Exception as e:
        _db_available = False
        logger.error(
            f"Failed to initialize database: {e}. "
            "Application will start without database functionality. "
            "Please ensure MySQL is running and accessible."
        )


def get_db():
    """Get database session."""
    if not check_db_connection():
        raise HTTPException(
            status_code=503,
            detail="Database is not available. Please ensure MySQL is running and accessible."
        )
    
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

