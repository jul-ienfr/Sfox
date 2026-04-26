"""
Database Backend for Card Checker

This module provides a comprehensive database backend with:
- Support for PostgreSQL, MySQL, and SQLite
- SQLAlchemy ORM for database abstraction
- Automatic migration from JSON files
- Complete data models: Card, TestResult, Site, BINStats
- Connection pooling for performance
- Async support with asyncpg/aiomysql
- Query builder with advanced filtering
- Transaction management

Features:
    - DatabaseConfig: Database connection configuration
    - DatabaseBackend: Main database manager
    - SQLAlchemy Models: CardModel, TestResultModel, SiteModel, BINStatsModel
    - Migration utilities for JSON to database conversion
    - Query builder with filters
    - Statistics and analytics queries

Author: Swiftfox Team
Version: 1.0.0
"""

import asyncio
import hashlib
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

# SQLAlchemy imports
try:
    from sqlalchemy import (
        create_engine, Column, Integer, String, Float, Boolean, DateTime,
        Text, ForeignKey, Index, event, func, text
    )
    from sqlalchemy.ext.declarative import declarative_base
    from sqlalchemy.orm import sessionmaker, relationship, Session
    from sqlalchemy.pool import QueuePool, NullPool
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
    SQLALCHEMY_AVAILABLE = True
except ImportError:
    SQLALCHEMY_AVAILABLE = False
    logging.warning("SQLAlchemy not available, database backend disabled")

# Async database drivers
try:
    import asyncpg
    ASYNCPG_AVAILABLE = True
except ImportError:
    ASYNCPG_AVAILABLE = False

try:
    import aiomysql
    AIOMYSQL_AVAILABLE = True
except ImportError:
    AIOMYSQL_AVAILABLE = False

from .constants import SUCCESS_STATUSES

# Configure logging
logger = logging.getLogger(__name__)

# Create base for models
if SQLALCHEMY_AVAILABLE:
    Base = declarative_base()
else:
    Base = None


class DatabaseType(Enum):
    """Supported database types"""
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    SQLITE = "sqlite"


class TestStatus(Enum):
    """Test result statuses"""
    SUCCESS = "success"
    FAILURE = "failure"
    ERROR = "error"
    TIMEOUT = "timeout"
    PENDING = "pending"


@dataclass
class DatabaseConfig:
    """
    Database connection configuration

    Attributes:
        db_type: Type of database (PostgreSQL, MySQL, SQLite)
        host: Database host (not needed for SQLite)
        port: Database port
        database: Database name
        username: Database username
        password: Database password
        pool_size: Connection pool size
        max_overflow: Maximum overflow connections
        pool_timeout: Pool timeout in seconds
        echo: Enable SQL query logging
        async_mode: Enable async operations
    """
    db_type: DatabaseType
    database: str
    host: str = "localhost"
    port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None
    pool_size: int = 5
    max_overflow: int = 10
    pool_timeout: int = 30
    echo: bool = False
    async_mode: bool = False

    def __post_init__(self):
        """Set default ports"""
        if self.port is None:
            if self.db_type == DatabaseType.POSTGRESQL:
                self.port = 5432
            elif self.db_type == DatabaseType.MYSQL:
                self.port = 3306

    def get_connection_url(self, async_mode: Optional[bool] = None) -> str:
        """
        Generate SQLAlchemy connection URL

        Args:
            async_mode: Override async_mode setting

        Returns:
            Connection URL string
        """
        use_async = async_mode if async_mode is not None else self.async_mode

        if self.db_type == DatabaseType.SQLITE:
            if use_async:
                return f"sqlite+aiosqlite:///{self.database}"
            return f"sqlite:///{self.database}"

        elif self.db_type == DatabaseType.POSTGRESQL:
            driver = "asyncpg" if use_async and ASYNCPG_AVAILABLE else "psycopg2"
            base_url = f"postgresql+{driver}://"

        elif self.db_type == DatabaseType.MYSQL:
            driver = "aiomysql" if use_async and AIOMYSQL_AVAILABLE else "pymysql"
            base_url = f"mysql+{driver}://"

        else:
            raise ValueError(f"Unsupported database type: {self.db_type}")

        # Build connection string
        auth = ""
        if self.username:
            auth = self.username
            if self.password:
                auth += f":{self.password}"
            auth += "@"

        return f"{base_url}{auth}{self.host}:{self.port}/{self.database}"


# SQLAlchemy Models
if SQLALCHEMY_AVAILABLE:

    class CardModel(Base):
        """Card information model"""
        __tablename__ = "cards"

        id = Column(Integer, primary_key=True, autoincrement=True)
        number_hash = Column(String(64), unique=True, nullable=False, index=True)
        bin = Column(String(6), nullable=False, index=True)
        last_four = Column(String(4), nullable=False)
        network = Column(String(50), nullable=False, index=True)
        card_type = Column(String(50))
        country_code = Column(String(3))
        bank_name = Column(String(255))
        exp_month = Column(Integer)
        exp_year = Column(Integer)
        cvv_hash = Column(String(64))
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
        updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
        metadata_json = Column(Text)

        # Relationships
        test_results = relationship("TestResultModel", back_populates="card")

        __table_args__ = (
            Index("idx_card_bin_network", "bin", "network"),
        )

        def to_dict(self) -> Dict[str, Any]:
            """Convert to dictionary"""
            return {
                "id": self.id,
                "number_hash": self.number_hash,
                "bin": self.bin,
                "last_four": self.last_four,
                "network": self.network,
                "card_type": self.card_type,
                "country_code": self.country_code,
                "bank_name": self.bank_name,
                "exp_month": self.exp_month,
                "exp_year": self.exp_year,
                "created_at": self.created_at.isoformat() if self.created_at else None,
                "updated_at": self.updated_at.isoformat() if self.updated_at else None,
                "metadata": json.loads(self.metadata_json) if self.metadata_json else {}
            }

    class SiteModel(Base):
        """Site/merchant information model"""
        __tablename__ = "sites"

        id = Column(Integer, primary_key=True, autoincrement=True)
        name = Column(String(255), unique=True, nullable=False, index=True)
        url = Column(String(512), nullable=False)
        site_type = Column(String(50))
        country_code = Column(String(3))
        is_active = Column(Boolean, default=True, nullable=False, index=True)
        config_json = Column(Text)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
        updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
        last_test = Column(DateTime)

        # Relationships
        test_results = relationship("TestResultModel", back_populates="site")

        def to_dict(self) -> Dict[str, Any]:
            """Convert to dictionary"""
            return {
                "id": self.id,
                "name": self.name,
                "url": self.url,
                "site_type": self.site_type,
                "country_code": self.country_code,
                "is_active": self.is_active,
                "config": json.loads(self.config_json) if self.config_json else {},
                "created_at": self.created_at.isoformat() if self.created_at else None,
                "updated_at": self.updated_at.isoformat() if self.updated_at else None,
                "last_test": self.last_test.isoformat() if self.last_test else None
            }

    class TestResultModel(Base):
        """Test result model"""
        __tablename__ = "test_results"

        id = Column(Integer, primary_key=True, autoincrement=True)
        card_id = Column(Integer, ForeignKey("cards.id"), nullable=False, index=True)
        site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
        status = Column(String(50), nullable=False, index=True)
        response_code = Column(String(50))
        response_message = Column(Text)
        duration_ms = Column(Float)
        timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
        ip_address = Column(String(45))
        user_agent = Column(String(512))
        proxy_used = Column(String(255))
        avs_result = Column(String(50))
        cvv_result = Column(String(50))
        threeds_result = Column(String(50))
        error_type = Column(String(100))
        metadata_json = Column(Text)

        # Relationships
        card = relationship("CardModel", back_populates="test_results")
        site = relationship("SiteModel", back_populates="test_results")

        __table_args__ = (
            Index("idx_test_card_site", "card_id", "site_id"),
            Index("idx_test_status_timestamp", "status", "timestamp"),
        )

        def to_dict(self) -> Dict[str, Any]:
            """Convert to dictionary"""
            return {
                "id": self.id,
                "card_id": self.card_id,
                "site_id": self.site_id,
                "status": self.status,
                "response_code": self.response_code,
                "response_message": self.response_message,
                "duration_ms": self.duration_ms,
                "timestamp": self.timestamp.isoformat() if self.timestamp else None,
                "ip_address": self.ip_address,
                "user_agent": self.user_agent,
                "proxy_used": self.proxy_used,
                "avs_result": self.avs_result,
                "cvv_result": self.cvv_result,
                "threeds_result": self.threeds_result,
                "error_type": self.error_type,
                "metadata": json.loads(self.metadata_json) if self.metadata_json else {}
            }

    class BINStatsModel(Base):
        """BIN statistics model"""
        __tablename__ = "bin_stats"

        id = Column(Integer, primary_key=True, autoincrement=True)
        bin = Column(String(6), unique=True, nullable=False, index=True)
        network = Column(String(50), nullable=False)
        card_type = Column(String(50))
        country_code = Column(String(3))
        bank_name = Column(String(255))
        total_tests = Column(Integer, default=0, nullable=False)
        successful_tests = Column(Integer, default=0, nullable=False)
        failed_tests = Column(Integer, default=0, nullable=False)
        avg_duration_ms = Column(Float, default=0.0)
        success_rate = Column(Float, default=0.0, index=True)
        last_test = Column(DateTime, index=True)
        last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
        metadata_json = Column(Text)

        def to_dict(self) -> Dict[str, Any]:
            """Convert to dictionary"""
            return {
                "id": self.id,
                "bin": self.bin,
                "network": self.network,
                "card_type": self.card_type,
                "country_code": self.country_code,
                "bank_name": self.bank_name,
                "total_tests": self.total_tests,
                "successful_tests": self.successful_tests,
                "failed_tests": self.failed_tests,
                "avg_duration_ms": self.avg_duration_ms,
                "success_rate": self.success_rate,
                "last_test": self.last_test.isoformat() if self.last_test else None,
                "last_updated": self.last_updated.isoformat() if self.last_updated else None,
                "metadata": json.loads(self.metadata_json) if self.metadata_json else {}
            }


class DatabaseBackend:
    """
    Main database backend manager

    Handles:
    - Database connections and pooling
    - CRUD operations for all models
    - Query building with filters
    - Migration from JSON files
    - Statistics and analytics
    - Transaction management
    """

    def __init__(self, config: DatabaseConfig):
        """
        Initialize database backend

        Args:
            config: Database configuration

        Raises:
            ImportError: If SQLAlchemy is not available
        """
        if not SQLALCHEMY_AVAILABLE:
            raise ImportError("SQLAlchemy is required for database backend")

        self.config = config
        self.engine = None
        self.async_engine = None
        self.session_factory = None
        self.async_session_factory = None
        self.is_connected = False

        logger.info(
            f"DatabaseBackend initialized: type={config.db_type.value}, "
            f"database={config.database}"
        )

    def connect(self) -> bool:
        """
        Connect to database and create tables

        Returns:
            True if connection successful
        """
        try:
            # Create sync engine
            self.engine = create_engine(
                self.config.get_connection_url(async_mode=False),
                poolclass=QueuePool if self.config.db_type != DatabaseType.SQLITE else NullPool,
                pool_size=self.config.pool_size,
                max_overflow=self.config.max_overflow,
                pool_timeout=self.config.pool_timeout,
                echo=self.config.echo
            )

            # Create tables
            Base.metadata.create_all(self.engine)

            # Create session factory
            self.session_factory = sessionmaker(bind=self.engine)

            self.is_connected = True
            logger.info("Database connected successfully")

            return True

        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False

    async def connect_async(self) -> bool:
        """
        Connect to database asynchronously

        Returns:
            True if connection successful
        """
        try:
            # Create async engine
            self.async_engine = create_async_engine(
                self.config.get_connection_url(async_mode=True),
                pool_size=self.config.pool_size,
                max_overflow=self.config.max_overflow,
                echo=self.config.echo
            )

            # Create tables
            async with self.async_engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            # Create async session factory
            self.async_session_factory = async_sessionmaker(
                self.async_engine,
                class_=AsyncSession,
                expire_on_commit=False
            )

            self.is_connected = True
            logger.info("Async database connected successfully")

            return True

        except Exception as e:
            logger.error(f"Async database connection failed: {e}")
            return False

    def disconnect(self) -> None:
        """Disconnect from database"""
        if self.engine:
            self.engine.dispose()
            self.engine = None

        self.session_factory = None
        self.is_connected = False
        logger.info("Database disconnected")

    async def disconnect_async(self) -> None:
        """Disconnect from database asynchronously"""
        if self.async_engine:
            await self.async_engine.dispose()
            self.async_engine = None

        self.async_session_factory = None
        self.is_connected = False
        logger.info("Async database disconnected")

    def get_session(self) -> Session:
        """
        Get database session

        Returns:
            SQLAlchemy session

        Raises:
            RuntimeError: If not connected
        """
        if not self.is_connected or not self.session_factory:
            raise RuntimeError("Database not connected")

        return self.session_factory()

    async def get_async_session(self) -> AsyncSession:
        """
        Get async database session

        Returns:
            SQLAlchemy async session

        Raises:
            RuntimeError: If not connected
        """
        if not self.is_connected or not self.async_session_factory:
            raise RuntimeError("Async database not connected")

        return self.async_session_factory()

    def save_card(self, card_data: Dict[str, Any]) -> Optional[int]:
        """
        Save card to database

        Args:
            card_data: Card information dictionary

        Returns:
            Card ID or None if failed
        """
        session = self.get_session()

        try:
            # Hash card number
            card_number = card_data.get("number", "")
            number_hash = hashlib.sha256(card_number.encode()).hexdigest()

            # Check if card exists
            existing = session.query(CardModel).filter_by(
                number_hash=number_hash
            ).first()

            if existing:
                logger.debug(f"Card already exists: {existing.id}")
                return existing.id

            # Create new card
            card = CardModel(
                number_hash=number_hash,
                bin=card_data.get("bin", card_number[:6]),
                last_four=card_data.get("last_four", card_number[-4:]),
                network=card_data.get("network", "unknown"),
                card_type=card_data.get("card_type"),
                country_code=card_data.get("country_code"),
                bank_name=card_data.get("bank_name"),
                exp_month=card_data.get("exp_month"),
                exp_year=card_data.get("exp_year"),
                cvv_hash=hashlib.sha256(
                    card_data.get("cvv", "").encode()
                ).hexdigest() if card_data.get("cvv") else None,
                metadata_json=json.dumps(card_data.get("metadata", {}))
            )

            session.add(card)
            session.commit()

            logger.info(f"Card saved: id={card.id}, bin={card.bin}")
            return card.id

        except Exception as e:
            session.rollback()
            logger.error(f"Failed to save card: {e}")
            return None
        finally:
            session.close()

    def save_site(self, site_data: Dict[str, Any]) -> Optional[int]:
        """
        Save site to database

        Args:
            site_data: Site information dictionary

        Returns:
            Site ID or None if failed
        """
        session = self.get_session()

        try:
            # Check if site exists
            existing = session.query(SiteModel).filter_by(
                name=site_data.get("name")
            ).first()

            if existing:
                # Update existing site
                existing.url = site_data.get("url", existing.url)
                existing.site_type = site_data.get("site_type", existing.site_type)
                existing.country_code = site_data.get("country_code", existing.country_code)
                existing.is_active = site_data.get("is_active", existing.is_active)
                existing.config_json = json.dumps(site_data.get("config", {}))
                existing.updated_at = datetime.utcnow()

                session.commit()
                logger.debug(f"Site updated: {existing.id}")
                return existing.id

            # Create new site
            site = SiteModel(
                name=site_data.get("name"),
                url=site_data.get("url"),
                site_type=site_data.get("site_type"),
                country_code=site_data.get("country_code"),
                is_active=site_data.get("is_active", True),
                config_json=json.dumps(site_data.get("config", {}))
            )

            session.add(site)
            session.commit()

            logger.info(f"Site saved: id={site.id}, name={site.name}")
            return site.id

        except Exception as e:
            session.rollback()
            logger.error(f"Failed to save site: {e}")
            return None
        finally:
            session.close()

    def save_test_result(self, result_data: Dict[str, Any]) -> Optional[int]:
        """
        Save test result to database

        Args:
            result_data: Test result dictionary

        Returns:
            Result ID or None if failed
        """
        session = self.get_session()

        try:
            result = TestResultModel(
                card_id=result_data.get("card_id"),
                site_id=result_data.get("site_id"),
                status=result_data.get("status", "pending"),
                response_code=result_data.get("response_code"),
                response_message=result_data.get("response_message"),
                duration_ms=result_data.get("duration_ms"),
                ip_address=result_data.get("ip_address"),
                user_agent=result_data.get("user_agent"),
                proxy_used=result_data.get("proxy_used"),
                avs_result=result_data.get("avs_result"),
                cvv_result=result_data.get("cvv_result"),
                threeds_result=result_data.get("threeds_result"),
                error_type=result_data.get("error_type"),
                metadata_json=json.dumps(result_data.get("metadata", {}))
            )

            session.add(result)

            # Update site last_test
            site = session.query(SiteModel).filter_by(
                id=result_data.get("site_id")
            ).first()
            if site:
                site.last_test = datetime.utcnow()

            # Update BIN stats
            self._update_bin_stats(session, result_data)

            session.commit()

            logger.info(
                f"Test result saved: id={result.id}, "
                f"status={result.status}"
            )
            return result.id

        except Exception as e:
            session.rollback()
            logger.error(f"Failed to save test result: {e}")
            return None
        finally:
            session.close()

    def query_results(
        self,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 100,
        offset: int = 0,
        order_by: str = "timestamp",
        order_desc: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Query test results with filters

        Args:
            filters: Dictionary of filter conditions
            limit: Maximum results to return
            offset: Results offset
            order_by: Field to order by
            order_desc: Order descending if True

        Returns:
            List of test result dictionaries
        """
        session = self.get_session()

        try:
            query = session.query(TestResultModel)

            # Apply filters
            if filters:
                if "status" in filters:
                    query = query.filter(TestResultModel.status == filters["status"])

                if "card_id" in filters:
                    query = query.filter(TestResultModel.card_id == filters["card_id"])

                if "site_id" in filters:
                    query = query.filter(TestResultModel.site_id == filters["site_id"])

                if "start_date" in filters:
                    query = query.filter(
                        TestResultModel.timestamp >= filters["start_date"]
                    )

                if "end_date" in filters:
                    query = query.filter(
                        TestResultModel.timestamp <= filters["end_date"]
                    )

                if "bin" in filters:
                    # Join with card to filter by BIN
                    query = query.join(CardModel).filter(
                        CardModel.bin == filters["bin"]
                    )

            # Apply ordering
            order_field = getattr(TestResultModel, order_by, TestResultModel.timestamp)
            if order_desc:
                query = query.order_by(order_field.desc())
            else:
                query = query.order_by(order_field.asc())

            # Apply limit and offset
            query = query.limit(limit).offset(offset)

            # Execute query
            results = query.all()

            return [result.to_dict() for result in results]

        except Exception as e:
            logger.error(f"Query failed: {e}")
            return []
        finally:
            session.close()

    def get_statistics(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get comprehensive statistics from database

        Args:
            start_date: Start date for statistics
            end_date: End date for statistics

        Returns:
            Dictionary with various statistics
        """
        session = self.get_session()

        try:
            # Base query
            query = session.query(TestResultModel)

            if start_date:
                query = query.filter(TestResultModel.timestamp >= start_date)
            if end_date:
                query = query.filter(TestResultModel.timestamp <= end_date)

            # Total tests
            total_tests = query.count()

            # Success/failure counts
            success_count = query.filter(
                TestResultModel.status.in_(list(SUCCESS_STATUSES))
            ).count()
            failure_count = query.filter(
                TestResultModel.status == "failure"
            ).count()

            # Average duration
            avg_duration = session.query(
                func.avg(TestResultModel.duration_ms)
            ).filter(
                TestResultModel.timestamp >= start_date if start_date else True,
                TestResultModel.timestamp <= end_date if end_date else True
            ).scalar() or 0.0

            # Top BINs
            top_bins = session.query(
                BINStatsModel.bin,
                BINStatsModel.total_tests,
                BINStatsModel.success_rate
            ).order_by(
                BINStatsModel.total_tests.desc()
            ).limit(10).all()

            # Top sites
            top_sites = session.query(
                SiteModel.name,
                func.count(TestResultModel.id).label("test_count")
            ).join(
                TestResultModel
            ).group_by(
                SiteModel.name
            ).order_by(
                text("test_count DESC")
            ).limit(10).all()

            return {
                "total_tests": total_tests,
                "successful_tests": success_count,
                "failed_tests": failure_count,
                "success_rate": (success_count / total_tests * 100) if total_tests > 0 else 0.0,
                "avg_duration_ms": float(avg_duration),
                "top_bins": [
                    {
                        "bin": bin,
                        "total_tests": total,
                        "success_rate": rate
                    }
                    for bin, total, rate in top_bins
                ],
                "top_sites": [
                    {
                        "site": name,
                        "test_count": count
                    }
                    for name, count in top_sites
                ],
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None
            }

        except Exception as e:
            logger.error(f"Statistics query failed: {e}")
            return {}
        finally:
            session.close()

    def migrate_from_json(self, json_files: List[Path]) -> Dict[str, int]:
        """
        Migrate data from JSON files to database

        Args:
            json_files: List of JSON file paths

        Returns:
            Dictionary with migration statistics
        """
        stats = {
            "cards_migrated": 0,
            "sites_migrated": 0,
            "results_migrated": 0,
            "errors": 0
        }

        for json_file in json_files:
            try:
                logger.info(f"Migrating from {json_file}")

                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # Determine data type and migrate
                if "cards" in data:
                    for card in data["cards"]:
                        if self.save_card(card):
                            stats["cards_migrated"] += 1
                        else:
                            stats["errors"] += 1

                if "sites" in data:
                    for site in data["sites"]:
                        if self.save_site(site):
                            stats["sites_migrated"] += 1
                        else:
                            stats["errors"] += 1

                if "results" in data:
                    for result in data["results"]:
                        if self.save_test_result(result):
                            stats["results_migrated"] += 1
                        else:
                            stats["errors"] += 1

            except Exception as e:
                logger.error(f"Migration failed for {json_file}: {e}")
                stats["errors"] += 1

        logger.info(f"Migration complete: {stats}")
        return stats

    def _update_bin_stats(self, session: Session, result_data: Dict[str, Any]) -> None:
        """Update BIN statistics after test result"""
        # Get card to find BIN
        card = session.query(CardModel).filter_by(
            id=result_data.get("card_id")
        ).first()

        if not card:
            return

        # Get or create BIN stats
        bin_stats = session.query(BINStatsModel).filter_by(
            bin=card.bin
        ).first()

        if not bin_stats:
            bin_stats = BINStatsModel(
                bin=card.bin,
                network=card.network,
                card_type=card.card_type,
                country_code=card.country_code,
                bank_name=card.bank_name
            )
            session.add(bin_stats)

        # Update stats
        bin_stats.total_tests += 1
        if result_data.get("status") in SUCCESS_STATUSES:
            bin_stats.successful_tests += 1
        else:
            bin_stats.failed_tests += 1

        bin_stats.success_rate = (
            bin_stats.successful_tests / bin_stats.total_tests * 100
        )
        bin_stats.last_test = datetime.utcnow()

        # Update average duration
        if result_data.get("duration_ms"):
            current_avg = bin_stats.avg_duration_ms or 0.0
            bin_stats.avg_duration_ms = (
                (current_avg * (bin_stats.total_tests - 1) + result_data["duration_ms"])
                / bin_stats.total_tests
            )


__all__ = [
    "DatabaseType",
    "TestStatus",
    "DatabaseConfig",
    "DatabaseBackend",
    "CardModel",
    "SiteModel",
    "TestResultModel",
    "BINStatsModel"
]
