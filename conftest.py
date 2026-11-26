import os
import sys

# Force testing environment and in-memory SQLite before anything else is imported
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "interview-test-secret-key-32-chars-long!"
os.environ["TESTING"] = "true"

# Add both project root and backend folder to sys.path
proj_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, proj_root)
sys.path.insert(0, os.path.join(proj_root, "backend"))

# Pre-initialize schema in memory for tests
from app.database import engine, Base
from app.models import schema
Base.metadata.create_all(bind=engine)
