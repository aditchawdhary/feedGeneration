# schemas.py
from pydantic import BaseModel, validator, Field
from typing import List, Optional
from datetime import datetime
import uuid as uuid_lib

class FileInfo(BaseModel):
    name: str
    size: int = Field(..., gt=0)
    type: str
    client_id: str
    
    @validator('size')
    def validate_size(cls, v):
        from config import settings
        if v > settings.MAX_FILE_SIZE:
            raise ValueError(f'File size exceeds maximum of {settings.MAX_FILE_SIZE} bytes')
        return v
    
    @validator('type')
    def validate_type(cls, v):
        from config import settings
        if v not in settings.ALLOWED_IMAGE_TYPES:
            raise ValueError(f'File type {v} not allowed')
        return v

class CreatePostRequest(BaseModel):
    neighborhood_id: str
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1)
    category: str
    files: List[FileInfo]
    
    @validator('files')
    def validate_files(cls, v):
        from config import settings
        if len(v) > settings.MAX_IMAGES_PER_POST:
            raise ValueError(f'Maximum {settings.MAX_IMAGES_PER_POST} images allowed')
        
        total_size = sum(file.size for file in v)
        if total_size > settings.MAX_TOTAL_SIZE:
            raise ValueError(f'Total file size exceeds {settings.MAX_TOTAL_SIZE} bytes')
        
        return v

class UploadUrlInfo(BaseModel):
    file_id: str
    client_id: str
    upload_url: str
    cdn_url: str
    expires_at: datetime

class CreatePostResponse(BaseModel):
    post_id: str
    status: str
    upload_urls: List[UploadUrlInfo]
    created_at: datetime
    expires_at: datetime

class UploadedFileInfo(BaseModel):
    file_id: str
    etag: Optional[str] = None

class ConfirmPostRequest(BaseModel):
    uploaded_files: List[UploadedFileInfo]
