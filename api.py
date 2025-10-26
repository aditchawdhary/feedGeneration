# api.py (CORRECTED)
import json 
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import uuid
from typing import List

from config import settings
from aws_client import s3_client
from database import get_db
from models import Post, PendingUpload, PostStatus, UploadStatus
from schemas import (
    CreatePostRequest, CreatePostResponse, 
    ConfirmPostRequest, UploadUrlInfo
)

app = FastAPI()
security = HTTPBearer()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    """
    Extract and validate user from JWT token
    This is a placeholder - implement your actual auth logic
    """
    # TODO: Implement JWT validation
    # token = credentials.credentials
    # user = decode_jwt(token)
    
    # Mock user for demonstration
    return {
        "id": "1234",
        "name": "John Doe",
        "email": "john@example.com"
    }

@app.post(
    "/api/v1/posts/upload-urls", 
    response_model=CreatePostResponse,
    status_code=status.HTTP_200_OK
)
async def request_upload_urls(
    request: CreatePostRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Step 1: Request pre-signed URLs for uploading images
    
    This endpoint:
    1. Creates a post in 'pending' state
    2. Generates pre-signed S3 URLs for each image
    3. Returns URLs and metadata to client
    """
    try:
        # Validate user has access to neighborhood
        # TODO: Add neighborhood membership check
        # if not has_neighborhood_access(current_user["id"], request.neighborhood_id):
        #     raise HTTPException(status_code=403, detail="Not a member of this neighborhood")
        
        # Create post in pending state
        post_id = str(uuid.uuid4())
        current_time = datetime.utcnow()
        expires_at = current_time + timedelta(seconds=settings.PRESIGNED_URL_EXPIRY)
        
        post = Post(
            id=post_id,
            author_id=current_user["id"],
            neighborhood_id=request.neighborhood_id,
            title=request.title,
            content=request.content,
            category=request.category,
            status=PostStatus.PENDING,
            created_at=current_time
        )
        db.add(post)
        
        # Generate upload URLs for each file
        upload_urls: List[UploadUrlInfo] = []
        
        for file_info in request.files:
            # Generate unique file ID
            file_id = str(uuid.uuid4())
            
            # Get file extension
            file_extension = file_info.name.split('.')[-1].lower()
            
            # Construct S3 key (path in S3)
            s3_key = f"posts/{post_id}/{file_id}.{file_extension}"
            
            # Generate pre-signed URL using boto3
            presigned_url = s3_client.generate_presigned_upload_url(
                s3_key=s3_key,
                content_type=file_info.type,
                content_length=file_info.size,
                expires_in=settings.PRESIGNED_URL_EXPIRY  # ← FIXED: settings not setting
            )
            
            # Construct public URL
            public_url = f"{settings.PUBLIC_IMAGE_URL}/{s3_key}"  # ← FIXED: Use PUBLIC_IMAGE_URL from config
            
            # Save pending upload record
            pending_upload = PendingUpload(
                post_id=post_id,
                file_id=file_id,
                s3_key=s3_key,
                expected_size=file_info.size,
                status=UploadStatus.AWAITING_UPLOAD,
                created_at=current_time,
                expires_at=expires_at
            )
            db.add(pending_upload)
            
            # Add to response
            upload_urls.append(UploadUrlInfo(
                file_id=str(file_id),
                client_id=file_info.client_id,
                upload_url=presigned_url,
                cdn_url=public_url,
                expires_at=expires_at
            ))
        
        # Commit all changes
        db.commit()
        
        # Return response
        return CreatePostResponse(
            post_id=str(post_id),
            status=PostStatus.PENDING.value,
            upload_urls=upload_urls,
            created_at=current_time,
            expires_at=expires_at
        )
        
    except ValueError as e:  # ← FIXED: Added 'as e'
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.post(
    "/api/v1/posts/{post_id}/confirm",
    status_code=status.HTTP_200_OK
)
async def confirm_post_upload(
    post_id: str,
    request: ConfirmPostRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Step 2: Confirm uploads and publish the post
    
    This endpoint:
    1. Verifies all files were uploaded to S3
    2. Updates post status to 'published'
    3. Triggers feed fan-out
    """
    try:
        # Get post
        post = db.query(Post).filter(Post.id == post_id).first()
        if not post:
            raise HTTPException(status_code=404, detail="Post not found")
        
        # Verify ownership
        if post.author_id != current_user["id"]:
            raise HTTPException(status_code=403, detail="Not authorized to confirm this post")
        
        # Check if already published
        if post.status == PostStatus.PUBLISHED:
            raise HTTPException(status_code=400, detail="Post already published")
        
        # Get all pending uploads
        pending_uploads = db.query(PendingUpload).filter(
            PendingUpload.post_id == post_id
        ).all()
        
        if not pending_uploads:
            raise HTTPException(status_code=400, detail="No pending uploads found")
        
        # Verify all files were uploaded
        uploaded_file_ids = {uf.file_id for uf in request.uploaded_files}
        media_urls = []
        
        for upload in pending_uploads:
            if upload.file_id not in uploaded_file_ids:
                raise HTTPException(
                    status_code=400, 
                    detail=f"File {upload.file_id} was not uploaded"
                )
            
            # Verify file exists in S3
            if not s3_client.check_object_exists(upload.s3_key):
                raise HTTPException(
                    status_code=400,
                    detail=f"File {upload.file_id} not found in storage"
                )
            
            # Optional: Verify file size
            actual_size = s3_client.get_object_size(upload.s3_key)
            if actual_size != upload.expected_size:
                raise HTTPException(
                    status_code=400,
                    detail=f"File {upload.file_id} size mismatch. Expected {upload.expected_size}, got {actual_size}"
                )
            
            # Update upload status
            upload.status = UploadStatus.UPLOADED
            
            # Construct public URL
            public_url = f"{settings.PUBLIC_IMAGE_URL}/{upload.s3_key}"  # ← FIXED
            media_urls.append(public_url)
        
        # Update post
        post.media_urls = json.dumps(media_urls)
        post.status = PostStatus.PUBLISHED
        post.published_at = datetime.utcnow()
        
        db.commit()
        
        # Trigger async operations (feed fan-out, notifications, etc.)
        # TODO: Publish to message queue
        # await publish_event('post_created', {'post_id': str(post_id)})
        
        return {
            "status": "published",
            "post_id": str(post_id),
            "media_urls": media_urls,
            "published_at": post.published_at.isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")