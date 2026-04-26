# Addon Database ORM

Generic database backend with SQLAlchemy ORM for Swiftfox.

## Overview

This addon provides a comprehensive database infrastructure layer that can be used by any Swiftfox addon. It offers:

- Multi-database support (PostgreSQL, MySQL, SQLite)
- SQLAlchemy ORM abstraction
- Connection pooling
- Async/sync operations
- Transaction management
- Migration utilities

**Important Note**: This addon contains the generic database infrastructure. The Card-Checker specific models (CardModel, TestResultModel, etc.) are included in the backend module but are meant as reference examples. When using this addon in other contexts, you should create your own models.

## Features

- **Multi-Database Support**:
  - PostgreSQL (with asyncpg for async)
  - MySQL (with aiomysql for async)
  - SQLite (with aiosqlite for async)

- **Connection Management**:
  - Connection pooling with configurable size
  - Pool overflow and timeout settings
  - Automatic reconnection handling

- **Query Building**:
  - SQLAlchemy ORM queries
  - Filter support
  - Ordering and pagination
  - Relationship handling

- **Transaction Support**:
  - Automatic commit/rollback
  - Session management
  - Context managers

- **Migration Support**:
  - Automatic table creation
  - JSON to database migration
  - Schema versioning support

## Installation

### Required Dependencies

```bash
pip install sqlalchemy>=2.0.0
```

### Optional Database Drivers

```bash
# PostgreSQL
pip install psycopg2-binary  # Sync
pip install asyncpg          # Async

# MySQL
pip install pymysql          # Sync
pip install aiomysql         # Async

# SQLite
pip install aiosqlite        # Async (sync is built-in)
```

## Quick Start

### Basic Usage (Sync)

```python
from addons.addon_database_orm import (
    DatabaseBackend,
    DatabaseConfig,
    DatabaseType
)

# Configure database
config = DatabaseConfig(
    db_type=DatabaseType.SQLITE,
    database="myapp.db"
)

# Create backend
db = DatabaseBackend(config)

# Connect
db.connect()

# Now you can use the database
# (Create your own models - see Model Creation section)
```

### PostgreSQL Configuration

```python
config = DatabaseConfig(
    db_type=DatabaseType.POSTGRESQL,
    host="localhost",
    port=5432,
    database="mydb",
    username="user",
    password="secret",
    pool_size=5,
    max_overflow=10,
    pool_timeout=30
)

db = DatabaseBackend(config)
db.connect()
```

### MySQL Configuration

```python
config = DatabaseConfig(
    db_type=DatabaseType.MYSQL,
    host="localhost",
    port=3306,
    database="mydb",
    username="user",
    password="secret"
)

db = DatabaseBackend(config)
db.connect()
```

### Async Usage

```python
config = DatabaseConfig(
    db_type=DatabaseType.POSTGRESQL,
    database="mydb",
    username="user",
    password="secret",
    async_mode=True
)

db = DatabaseBackend(config)
await db.connect_async()

# Use async session
async_session = await db.get_async_session()
# ... perform async queries ...
```

## Creating Your Own Models

The addon includes Card-Checker specific models as examples, but you should create your own models for your addon:

```python
from sqlalchemy import Column, Integer, String, DateTime
from addons.addon_database_orm import Base
from datetime import datetime

class MyModel(Base):
    """Your custom model"""
    __tablename__ = 'my_table'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    value = Column(String(512))
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "value": self.value,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
```

### Using Your Models

```python
# Create tables
db.connect()
Base.metadata.create_all(db.engine)

# Insert data
session = db.get_session()
item = MyModel(name="test", value="123")
session.add(item)
session.commit()

# Query data
results = session.query(MyModel).filter(MyModel.name == "test").all()
for result in results:
    print(result.to_dict())

session.close()
```

## API Reference

### DatabaseConfig

Configuration for database connection.

```python
config = DatabaseConfig(
    db_type=DatabaseType.POSTGRESQL,  # Database type
    database="dbname",                # Database name
    host="localhost",                 # Host (not needed for SQLite)
    port=5432,                       # Port (auto-detected if not specified)
    username="user",                 # Username (optional)
    password="pass",                 # Password (optional)
    pool_size=5,                     # Connection pool size
    max_overflow=10,                 # Max overflow connections
    pool_timeout=30,                 # Pool timeout in seconds
    echo=False,                      # Enable SQL query logging
    async_mode=False                 # Enable async operations
)
```

### DatabaseBackend

Main database backend manager.

#### Methods

**Sync Operations:**
- `connect() -> bool`: Connect to database
- `disconnect()`: Disconnect from database
- `get_session() -> Session`: Get database session
- `save_card(card_data: Dict) -> Optional[int]`: Save card (Card-Checker specific)
- `save_site(site_data: Dict) -> Optional[int]`: Save site (Card-Checker specific)
- `save_test_result(result_data: Dict) -> Optional[int]`: Save test result (Card-Checker specific)
- `query_results(filters, limit, offset, order_by, order_desc) -> List[Dict]`: Query results
- `get_statistics(start_date, end_date) -> Dict`: Get statistics
- `migrate_from_json(json_files: List[Path]) -> Dict`: Migrate from JSON

**Async Operations:**
- `await connect_async() -> bool`: Connect asynchronously
- `await disconnect_async()`: Disconnect asynchronously
- `await get_async_session() -> AsyncSession`: Get async session

## Example Models Reference

The addon includes these Card-Checker specific models as examples:

### CardModel
Card information with hashed numbers, BIN tracking, network details.

### SiteModel
Merchant/site information with URL, configuration, and activity tracking.

### TestResultModel
Test results with card/site relationships, response codes, timing, and metadata.

### BINStatsModel
BIN-level statistics with success rates and performance metrics.

**Note**: These are specific to Card-Checker. For your addon, create models appropriate to your domain.

## Advanced Usage

### Custom Queries

```python
from sqlalchemy import func, and_, or_

session = db.get_session()

# Complex query
results = session.query(MyModel).filter(
    and_(
        MyModel.created_at >= start_date,
        MyModel.created_at <= end_date,
        MyModel.name.like('%search%')
    )
).order_by(MyModel.created_at.desc()).limit(100).all()

session.close()
```

### Transactions

```python
session = db.get_session()
try:
    # Multiple operations
    item1 = MyModel(name="test1")
    item2 = MyModel(name="test2")
    session.add(item1)
    session.add(item2)

    # Commit all at once
    session.commit()
except Exception as e:
    # Rollback on error
    session.rollback()
    print(f"Error: {e}")
finally:
    session.close()
```

### Async Queries

```python
async def query_async():
    async_session = await db.get_async_session()

    from sqlalchemy import select
    stmt = select(MyModel).where(MyModel.name == "test")
    result = await async_session.execute(stmt)
    items = result.scalars().all()

    await async_session.close()
    return items
```

## Connection URLs

The backend automatically generates connection URLs:

```python
# SQLite
sqlite:///path/to/database.db

# PostgreSQL (sync)
postgresql+psycopg2://user:pass@host:5432/dbname

# PostgreSQL (async)
postgresql+asyncpg://user:pass@host:5432/dbname

# MySQL (sync)
mysql+pymysql://user:pass@host:3306/dbname

# MySQL (async)
mysql+aiomysql://user:pass@host:3306/dbname
```

## Best Practices

1. **Use Connection Pooling**: Configure appropriate pool size for your workload
2. **Close Sessions**: Always close sessions to return connections to pool
3. **Use Transactions**: Group related operations in transactions
4. **Index Properly**: Add indexes to frequently queried columns
5. **Async When Needed**: Use async for I/O bound operations
6. **Error Handling**: Always handle database errors gracefully

## Migration from JSON

If you have existing JSON data:

```python
from pathlib import Path

# Migrate from JSON files
json_files = [
    Path("data/cards.json"),
    Path("data/results.json")
]

stats = db.migrate_from_json(json_files)
print(f"Migrated {stats['cards_migrated']} cards")
print(f"Migrated {stats['results_migrated']} results")
print(f"Errors: {stats['errors']}")
```

## Performance Tips

1. **Batch Inserts**: Use `session.bulk_insert_mappings()` for large datasets
2. **Query Optimization**: Use `joinedload()` or `subqueryload()` for relationships
3. **Connection Pooling**: Tune pool size based on concurrent connections
4. **Lazy Loading**: Be aware of N+1 query problems
5. **Indexes**: Create indexes on foreign keys and frequently filtered columns

## Troubleshooting

### Connection Issues

```python
# Check if SQLAlchemy is available
from addons.addon_database_orm import SQLALCHEMY_AVAILABLE
if not SQLALCHEMY_AVAILABLE:
    print("SQLAlchemy not installed!")

# Check async driver availability
from addons.addon_database_orm import ASYNCPG_AVAILABLE, AIOMYSQL_AVAILABLE
```

### Pool Exhaustion

Increase pool size or max_overflow:

```python
config = DatabaseConfig(
    pool_size=10,      # Increase from default 5
    max_overflow=20    # Increase from default 10
)
```

## Examples

See the `examples/` directory for complete examples:

- `example_basic.py`: Basic CRUD operations
- `example_custom_models.py`: Creating custom models
- `example_async.py`: Async database operations
- `example_migration.py`: JSON to database migration

## Version History

### 1.0.0 (2026-02-11)
- Initial release
- Extracted from addon-card-checker
- Support for PostgreSQL, MySQL, SQLite
- Async/sync operations
- Connection pooling
- Transaction management
- Migration utilities

## License

Part of the Swiftfox project.

## Author

Swiftfox Team
