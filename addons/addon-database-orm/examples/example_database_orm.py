"""
Example usage of addon-database-orm

This example demonstrates:
- Database configuration
- Creating custom models
- CRUD operations
- Queries and filtering
- Statistics and analytics
"""

import asyncio
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from addons.addon_database_orm import (
    DatabaseBackend,
    DatabaseConfig,
    DatabaseType,
    Base,
    SQLALCHEMY_AVAILABLE
)

# Check if SQLAlchemy is available
if not SQLALCHEMY_AVAILABLE:
    print("ERROR: SQLAlchemy is not installed!")
    print("Please install: pip install sqlalchemy")
    sys.exit(1)

from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship


# ============================================================================
# Custom Models Example
# ============================================================================

class ProductModel(Base):
    """Example product model"""
    __tablename__ = 'products'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    price = Column(Float, nullable=False)
    stock = Column(Integer, default=0)
    category = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship
    orders = relationship("OrderModel", back_populates="product")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "price": self.price,
            "stock": self.stock,
            "category": self.category,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class OrderModel(Base):
    """Example order model"""
    __tablename__ = 'orders'

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    quantity = Column(Integer, nullable=False)
    total_price = Column(Float, nullable=False)
    customer_name = Column(String(255))
    status = Column(String(50), default='pending')
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship
    product = relationship("ProductModel", back_populates="orders")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "quantity": self.quantity,
            "total_price": self.total_price,
            "customer_name": self.customer_name,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


# ============================================================================
# Examples
# ============================================================================

def example_database_config():
    """Demonstrate database configuration"""
    print("=== Database Configuration Examples ===\n")

    # SQLite (simplest)
    sqlite_config = DatabaseConfig(
        db_type=DatabaseType.SQLITE,
        database="example.db"
    )
    print(f"SQLite URL: {sqlite_config.get_connection_url()}")

    # PostgreSQL
    postgres_config = DatabaseConfig(
        db_type=DatabaseType.POSTGRESQL,
        host="localhost",
        port=5432,
        database="mydb",
        username="user",
        password="secret",
        pool_size=5
    )
    print(f"PostgreSQL URL: {postgres_config.get_connection_url()}")

    # MySQL
    mysql_config = DatabaseConfig(
        db_type=DatabaseType.MYSQL,
        host="localhost",
        database="mydb",
        username="user",
        password="secret"
    )
    print(f"MySQL URL: {mysql_config.get_connection_url()}")


def example_basic_crud():
    """Basic CRUD operations"""
    print("\n\n=== Basic CRUD Operations ===\n")

    # Setup database
    config = DatabaseConfig(
        db_type=DatabaseType.SQLITE,
        database=":memory:"  # In-memory database for demo
    )

    db = DatabaseBackend(config)
    db.connect()

    # Create tables
    Base.metadata.create_all(db.engine)
    print("Tables created\n")

    # CREATE
    print("--- Creating products ---")
    session = db.get_session()

    products = [
        ProductModel(name="Laptop", price=999.99, stock=10, category="Electronics"),
        ProductModel(name="Mouse", price=29.99, stock=50, category="Electronics"),
        ProductModel(name="Desk", price=299.99, stock=5, category="Furniture"),
    ]

    for product in products:
        session.add(product)
        print(f"Added: {product.name} - ${product.price}")

    session.commit()

    # READ
    print("\n--- Reading all products ---")
    all_products = session.query(ProductModel).all()
    for product in all_products:
        print(f"ID {product.id}: {product.name} - ${product.price} (Stock: {product.stock})")

    # UPDATE
    print("\n--- Updating product ---")
    laptop = session.query(ProductModel).filter(ProductModel.name == "Laptop").first()
    if laptop:
        laptop.price = 899.99
        laptop.stock = 8
        session.commit()
        print(f"Updated: {laptop.name} - New price: ${laptop.price}, Stock: {laptop.stock}")

    # DELETE
    print("\n--- Deleting product ---")
    mouse = session.query(ProductModel).filter(ProductModel.name == "Mouse").first()
    if mouse:
        print(f"Deleting: {mouse.name}")
        session.delete(mouse)
        session.commit()

    # Verify
    print("\n--- Remaining products ---")
    remaining = session.query(ProductModel).all()
    for product in remaining:
        print(f"- {product.name}")

    session.close()
    db.disconnect()


def example_queries_and_filters():
    """Advanced queries and filtering"""
    print("\n\n=== Queries and Filters ===\n")

    config = DatabaseConfig(
        db_type=DatabaseType.SQLITE,
        database=":memory:"
    )

    db = DatabaseBackend(config)
    db.connect()
    Base.metadata.create_all(db.engine)

    # Add sample data
    session = db.get_session()

    products = [
        ProductModel(name="Gaming Laptop", price=1499.99, stock=3, category="Electronics"),
        ProductModel(name="Office Laptop", price=699.99, stock=15, category="Electronics"),
        ProductModel(name="Wireless Mouse", price=49.99, stock=30, category="Electronics"),
        ProductModel(name="Office Desk", price=399.99, stock=8, category="Furniture"),
        ProductModel(name="Chair", price=199.99, stock=12, category="Furniture"),
    ]

    for product in products:
        session.add(product)
    session.commit()

    # Query 1: Filter by category
    print("--- Electronics only ---")
    electronics = session.query(ProductModel).filter(
        ProductModel.category == "Electronics"
    ).all()
    for item in electronics:
        print(f"- {item.name}: ${item.price}")

    # Query 2: Price range
    print("\n--- Products under $500 ---")
    affordable = session.query(ProductModel).filter(
        ProductModel.price < 500
    ).all()
    for item in affordable:
        print(f"- {item.name}: ${item.price}")

    # Query 3: Low stock
    print("\n--- Low stock (< 10 items) ---")
    low_stock = session.query(ProductModel).filter(
        ProductModel.stock < 10
    ).all()
    for item in low_stock:
        print(f"- {item.name}: {item.stock} remaining")

    # Query 4: Ordering
    print("\n--- Most expensive products ---")
    expensive = session.query(ProductModel).order_by(
        ProductModel.price.desc()
    ).limit(3).all()
    for i, item in enumerate(expensive, 1):
        print(f"{i}. {item.name}: ${item.price}")

    # Query 5: Name search
    print("\n--- Products with 'Laptop' in name ---")
    laptops = session.query(ProductModel).filter(
        ProductModel.name.like('%Laptop%')
    ).all()
    for item in laptops:
        print(f"- {item.name}")

    session.close()
    db.disconnect()


def example_relationships():
    """Working with relationships"""
    print("\n\n=== Relationships (Products & Orders) ===\n")

    config = DatabaseConfig(
        db_type=DatabaseType.SQLITE,
        database=":memory:"
    )

    db = DatabaseBackend(config)
    db.connect()
    Base.metadata.create_all(db.engine)

    session = db.get_session()

    # Create products
    laptop = ProductModel(name="Laptop", price=999.99, stock=10, category="Electronics")
    mouse = ProductModel(name="Mouse", price=29.99, stock=50, category="Electronics")

    session.add(laptop)
    session.add(mouse)
    session.commit()

    # Create orders
    print("--- Creating orders ---")
    orders = [
        OrderModel(
            product_id=laptop.id,
            quantity=2,
            total_price=laptop.price * 2,
            customer_name="John Doe",
            status="completed"
        ),
        OrderModel(
            product_id=mouse.id,
            quantity=5,
            total_price=mouse.price * 5,
            customer_name="Jane Smith",
            status="pending"
        ),
        OrderModel(
            product_id=laptop.id,
            quantity=1,
            total_price=laptop.price,
            customer_name="Bob Johnson",
            status="completed"
        ),
    ]

    for order in orders:
        session.add(order)
        print(f"Order: {order.quantity}x {order.customer_name}")

    session.commit()

    # Query with relationships
    print("\n--- Orders with product details ---")
    all_orders = session.query(OrderModel).all()
    for order in all_orders:
        print(f"Customer: {order.customer_name}")
        print(f"  Product: {order.product.name}")
        print(f"  Quantity: {order.quantity}")
        print(f"  Total: ${order.total_price}")
        print(f"  Status: {order.status}")
        print()

    # Query products with their orders
    print("--- Products with order count ---")
    products = session.query(ProductModel).all()
    for product in products:
        order_count = len(product.orders)
        print(f"{product.name}: {order_count} orders")

    session.close()
    db.disconnect()


def example_statistics():
    """Statistics and aggregations"""
    print("\n\n=== Statistics and Aggregations ===\n")

    from sqlalchemy import func

    config = DatabaseConfig(
        db_type=DatabaseType.SQLITE,
        database=":memory:"
    )

    db = DatabaseBackend(config)
    db.connect()
    Base.metadata.create_all(db.engine)

    session = db.get_session()

    # Add sample data
    products = [
        ProductModel(name="Product A", price=100, stock=10, category="Cat1"),
        ProductModel(name="Product B", price=200, stock=5, category="Cat1"),
        ProductModel(name="Product C", price=150, stock=8, category="Cat2"),
        ProductModel(name="Product D", price=300, stock=3, category="Cat2"),
    ]

    for product in products:
        session.add(product)
    session.commit()

    # Count products
    total_products = session.query(func.count(ProductModel.id)).scalar()
    print(f"Total products: {total_products}")

    # Average price
    avg_price = session.query(func.avg(ProductModel.price)).scalar()
    print(f"Average price: ${avg_price:.2f}")

    # Total inventory value
    total_value = session.query(
        func.sum(ProductModel.price * ProductModel.stock)
    ).scalar()
    print(f"Total inventory value: ${total_value:.2f}")

    # Group by category
    print("\n--- Products by category ---")
    category_stats = session.query(
        ProductModel.category,
        func.count(ProductModel.id).label('count'),
        func.avg(ProductModel.price).label('avg_price')
    ).group_by(ProductModel.category).all()

    for category, count, avg_price in category_stats:
        print(f"{category}: {count} products, avg price ${avg_price:.2f}")

    session.close()
    db.disconnect()


def example_transactions():
    """Transaction management"""
    print("\n\n=== Transaction Management ===\n")

    config = DatabaseConfig(
        db_type=DatabaseType.SQLITE,
        database=":memory:"
    )

    db = DatabaseBackend(config)
    db.connect()
    Base.metadata.create_all(db.engine)

    # Successful transaction
    print("--- Successful transaction ---")
    session = db.get_session()
    try:
        product1 = ProductModel(name="Item 1", price=100, stock=5)
        product2 = ProductModel(name="Item 2", price=200, stock=10)

        session.add(product1)
        session.add(product2)
        session.commit()

        print("Transaction committed successfully")
        print(f"Added: {product1.name} and {product2.name}")

    except Exception as e:
        session.rollback()
        print(f"Transaction failed: {e}")
    finally:
        session.close()

    # Failed transaction (rollback)
    print("\n--- Failed transaction (rollback) ---")
    session = db.get_session()
    try:
        product3 = ProductModel(name="Item 3", price=150, stock=7)
        session.add(product3)

        # Simulate error
        raise Exception("Simulated error!")

        session.commit()  # This won't be reached

    except Exception as e:
        session.rollback()
        print(f"Transaction rolled back: {e}")
    finally:
        session.close()

    # Verify rollback worked
    print("\n--- Verify: Only 2 products should exist ---")
    session = db.get_session()
    count = session.query(func.count(ProductModel.id)).scalar()
    print(f"Total products: {count}")
    session.close()

    db.disconnect()


def main():
    """Run all examples"""
    print("=" * 60)
    print("Addon Database ORM - Examples")
    print("=" * 60)

    example_database_config()
    example_basic_crud()
    example_queries_and_filters()
    example_relationships()
    example_statistics()
    example_transactions()

    print("\n" + "=" * 60)
    print("All examples completed!")
    print("=" * 60)

    # Clean up
    db_file = Path("example.db")
    if db_file.exists():
        db_file.unlink()


if __name__ == "__main__":
    # Import func for statistics
    from sqlalchemy import func

    main()
