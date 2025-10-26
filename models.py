# models.py
from sqlalchemy import Column, String, Integer, BigInteger, DateTime, Text, Enum
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from datetime import datetime
import uuid
import enum

from database import Base

class PostStatus(str, enum.Enum):
    PENDING = "pending"
    PUBLISHED = "published"
    DELETED = "deleted"

class UploadStatus(str, enum.Enum):
    AWAITING_UPLOAD = "awaiting_upload"
    UPLOADED = "uploaded"
    FAILED = "failed"

class Post(Base):
    __tablename__ = "posts"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    author_id = Column(String(36), nullable=False, index=True)
    neighborhood_id = Column(String(36), nullable=False, index=True)
    category = Column(String(50))
    title = Column(String(255))
    content = Column(Text)
    media_urls = Column(Text)  # Store as JSON string for SQLite
    status = Column(String(20), default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)
    published_at = Column(DateTime, nullable=True)
    deleted_at = Column(DateTime, nullable=True)

class PendingUpload(Base):
    __tablename__ = "pending_uploads"
    
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    post_id = Column(String(36), nullable=False, index=True)
    file_id = Column(String(36), nullable=False, unique=True)
    s3_key = Column(String(500), nullable=False)
    expected_size = Column(BigInteger, nullable=False)
    status = Column(String(20), default="awaiting_upload")
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
