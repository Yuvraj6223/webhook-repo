import os
from dotenv import load_dotenv
from pymongo import MongoClient

# Load environment variables
load_dotenv()

class Config:
    """Configuration class for the Flask application."""
    
    # Flask Configuration
    SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'dev-secret-key')
    PORT = int(os.getenv('FLASK_PORT', 5000))
    
    # MongoDB Configuration
    MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017/github_events')
    
    # GitHub Webhook Configuration
    GITHUB_WEBHOOK_SECRET = os.getenv('GITHUB_WEBHOOK_SECRET')

# Initialize MongoDB client
def get_mongo_client():
    """Create and return a MongoDB client."""
    try:
        client = MongoClient(Config.MONGO_URI)
        # Test the connection
        client.admin.command('ping')
        return client
    except Exception as e:
        print(f"Error connecting to MongoDB: {e}")
        return None

# Get database instance
def get_db():
    """Get the database instance."""
    client = get_mongo_client()
    if client:
        return client.github_events
    return None
