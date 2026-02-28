from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import MongoClient
from config import settings

class Database:
    client: AsyncIOMotorClient = None
    sync_client: MongoClient = None

db = Database()

async def connect_to_mongo():
    """Create database connection."""
    db.client = AsyncIOMotorClient(settings.mongodb_url)
    db.sync_client = MongoClient(settings.mongodb_url)
    print("Connected to MongoDB.")

async def close_mongo_connection():
    """Close database connection."""
    if db.client:
        db.client.close()
        print("Disconnected from MongoDB.")

def get_database():
    """Get database instance."""
    return db.client[settings.database_name]

def get_sync_database():
    """Get synchronous database instance."""
    return db.sync_client[settings.database_name]
