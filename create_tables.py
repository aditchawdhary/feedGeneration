# create_tables.py
from database import engine, Base
from models import Post, PendingUpload

# Create all tables
Base.metadata.create_all(bind=engine)
print("✅ Database tables created successfully!")