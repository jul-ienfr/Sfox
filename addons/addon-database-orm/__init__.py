"""
Addon Database ORM - Generic database backend with SQLAlchemy

This addon provides comprehensive database functionality including:
- Support for PostgreSQL, MySQL, and SQLite
- SQLAlchemy ORM for database abstraction
- Connection pooling for performance
- Async support with asyncpg/aiomysql
- Transaction management
- Base models for easy extension

Usage:
    from addons.addon_database_orm import DatabaseBackend, DatabaseConfig, DatabaseType

    # Configure database
    config = DatabaseConfig(
        db_type=DatabaseType.POSTGRESQL,
        host="localhost",
        database="mydb",
        username="user",
        password="pass"
    )

    # Create backend
    db = DatabaseBackend(config)
    db.connect()

Note: The Card-Checker specific models (CardModel, TestResultModel, etc.)
      remain in addon-card-checker. This addon provides only the infrastructure.
"""

from .backend import (
    DatabaseType,
    TestStatus,
    DatabaseConfig,
    DatabaseBackend,
    # Note: Models are exported but marked as Card-Checker specific
    CardModel,
    SiteModel,
    TestResultModel,
    BINStatsModel,
    Base,
    SQLALCHEMY_AVAILABLE,
    ASYNCPG_AVAILABLE,
    AIOMYSQL_AVAILABLE
)

__version__ = "1.0.0"
__author__ = "Swiftfox Team"

__all__ = [
    # Core
    "DatabaseType",
    "TestStatus",
    "DatabaseConfig",
    "DatabaseBackend",
    # Models (Card-Checker specific - included for reference)
    "CardModel",
    "SiteModel",
    "TestResultModel",
    "BINStatsModel",
    "Base",
    # Availability flags
    "SQLALCHEMY_AVAILABLE",
    "ASYNCPG_AVAILABLE",
    "AIOMYSQL_AVAILABLE"
]
