# Nextdoor Post Creation System

A production-ready image upload system built with FastAPI and AWS S3, implementing a two-phase commit pattern for reliable post creation with multiple images.

## 🌟 Features

- **Direct S3 Uploads**: Images upload directly from client to S3 using presigned URLs (no server bandwidth bottleneck)
- **Two-Phase Commit**: Posts remain in PENDING state until all images are confirmed uploaded
- **Upload Verification**: Server validates file existence and size before publishing
- **RESTful API**: Clean FastAPI endpoints with Pydantic validation
- **Scalable Architecture**: Separates metadata (SQLite) from binary storage (S3)
- **Security**: Temporary presigned URLs (15-min expiry), JWT authentication ready
- **CLI Client**: Easy-to-use Python client for testing and automation

## 🏗️ Architecture

### High-Level Flow

```
Client → API: Request upload URLs
API → DB: Create post (PENDING) + track uploads
API → Client: Return presigned S3 URLs

Client → S3: Upload images directly
S3 → Client: Confirm uploads

Client → API: Confirm all uploads complete
API → S3: Verify files exist
API → DB: Publish post (PUBLISHED)
API → Client: Success!
```

### Components

- **FastAPI Server** (`api.py`): RESTful API with two main endpoints
- **SQLite Database** (`nextdoor.db`): Stores post metadata and upload tracking
- **AWS S3**: Binary image storage (`nextdoor-images` bucket)
- **Python Client** (`client.py`): CLI tool for creating posts

### Database Schema

**posts table**
- `id`: UUID (primary key)
- `author_id`: User UUID
- `neighborhood_id`: Neighborhood UUID
- `title`: Post title
- `content`: Post content
- `category`: Post category
- `media_urls`: JSON array of image URLs
- `status`: PENDING | PUBLISHED | DELETED
- `created_at`, `published_at`, `deleted_at`

**pending_uploads table**
- `id`: UUID (primary key)
- `post_id`: Foreign key to posts
- `file_id`: Unique file identifier
- `s3_key`: S3 object path
- `expected_size`: Expected file size in bytes
- `status`: AWAITING_UPLOAD | UPLOADED | FAILED
- `created_at`, `expires_at`

## 📋 Prerequisites

- Python 3.12+
- AWS Account with S3 access
- AWS credentials configured (`~/.aws/credentials`)
- FastAPI, SQLAlchemy, boto3, Pydantic

## 🚀 Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd feedGeneration
```

### 2. Create virtual environment

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install fastapi uvicorn sqlalchemy pydantic pydantic-settings boto3 requests
```

### 4. Configure AWS credentials

Ensure `~/.aws/credentials` contains your credentials:

```ini
[default]
aws_access_key_id = YOUR_ACCESS_KEY
aws_secret_access_key = YOUR_SECRET_KEY
```

### 5. Create S3 bucket

```bash
aws s3 mb s3://nextdoor-images --region us-east-1
```

### 6. Configure CORS (optional, for web clients)

```bash
aws s3api put-bucket-cors --bucket nextdoor-images --cors-configuration '{
  "CORSRules": [
    {
      "AllowedOrigins": ["*"],
      "AllowedMethods": ["GET", "PUT", "POST"],
      "AllowedHeaders": ["*"],
      "MaxAgeSeconds": 3000
    }
  ]
}'
```

### 7. Initialize database

```bash
python create_tables.py
```

## ⚙️ Configuration

Edit `config.py` to customize settings:

```python
class Settings(BaseSettings):
    # AWS Configuration
    AWS_REGION: str = "us-east-1"
    S3_BUCKET_NAME: str = "nextdoor-images"
    
    # Upload Configuration
    PRESIGNED_URL_EXPIRY: int = 900  # 15 minutes
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    MAX_TOTAL_SIZE: int = 50 * 1024 * 1024  # 50MB
    MAX_IMAGES_PER_POST: int = 10
    ALLOWED_IMAGE_TYPES: list = ["image/jpeg", "image/png", "image/webp", "image/gif"]
```

## 🏃 Running the Application

### Start the API server

```bash
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

Interactive API docs: `http://localhost:8000/docs`

### Create a post with images

```bash
python client.py \
  --title "Lost Dog" \
  --content "Have you seen this golden retriever?" \
  --category "lost_and_found" \
  --images photo1.jpg photo2.jpg photo3.jpg
```

## 📚 API Documentation

### POST `/api/v1/posts/upload-urls`

Request presigned upload URLs for creating a post.

**Request Body:**
```json
{
  "neighborhood_id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Post Title",
  "content": "Post content here",
  "category": "general",
  "files": [
    {
      "name": "image1.jpg",
      "size": 81415,
      "type": "image/jpeg",
      "client_id": "img_1"
    }
  ]
}
```

**Response:**
```json
{
  "post_id": "f31c85d4-0f21-494e-b48b-ad0961538b90",
  "status": "pending",
  "upload_urls": [
    {
      "file_id": "b1269619-6c62-414e-a144-6750d35dd260",
      "client_id": "img_1",
      "upload_url": "https://nextdoor-images.s3.amazonaws.com/...",
      "cdn_url": "https://nextdoor-images.s3.us-east-1.amazonaws.com/...",
      "expires_at": "2025-10-25T22:21:38.812368"
    }
  ],
  "created_at": "2025-10-25T22:06:38.812368",
  "expires_at": "2025-10-25T22:21:38.812368"
}
```

### POST `/api/v1/posts/{post_id}/confirm`

Confirm all images uploaded and publish the post.

**Request Body:**
```json
{
  "uploaded_files": [
    {
      "file_id": "b1269619-6c62-414e-a144-6750d35dd260",
      "etag": "abc123def456..."
    }
  ]
}
```

**Response:**
```json
{
  "status": "published",
  "post_id": "f31c85d4-0f21-494e-b48b-ad0961538b90",
  "media_urls": [
    "https://nextdoor-images.s3.us-east-1.amazonaws.com/posts/f31c85d4-0f21-494e-b48b-ad0961538b90/b1269619-6c62-414e-a144-6750d35dd260.jpg"
  ],
  "published_at": "2025-10-25T22:06:03.774704"
}
```

## 📁 Project Structure

```
feedGeneration/
├── api.py                  # FastAPI application with endpoints
├── client.py              # Python CLI client for testing
├── models.py              # SQLAlchemy database models
├── schemas.py             # Pydantic request/response schemas
├── database.py            # Database connection and session management
├── config.py              # Application configuration
├── aws_client.py          # S3 client wrapper with presigned URL generation
├── create_tables.py       # Database initialization script
├── nextdoor.db           # SQLite database file (created on first run)
├── test1.jpg, test2.jpg  # Sample test images
└── README.md             # This file
```

## 🧪 Testing

### Test with sample images

```bash
# Create test images (if you don't have any)
curl -o test1.jpg https://picsum.photos/800/600
curl -o test2.jpg https://picsum.photos/600/800
curl -o test3.jpg https://picsum.photos/1000/800

# Create a post
python client.py \
  --title "Test Post" \
  --content "This is a test post" \
  --category "general" \
  --images test1.jpg test2.jpg test3.jpg
```

### Verify uploads in S3

```bash
# List all posts
aws s3 ls s3://nextdoor-images/posts/

# List images for a specific post
aws s3 ls s3://nextdoor-images/posts/POST_ID/

# List all files recursively
aws s3 ls s3://nextdoor-images/ --recursive
```

### Check database

```bash
sqlite3 nextdoor.db "SELECT * FROM posts;"
sqlite3 nextdoor.db "SELECT * FROM pending_uploads;"
```

## 🐛 Troubleshooting

### Error: "AWS credentials not found"

**Solution:** Configure AWS credentials
```bash
aws configure
# OR manually edit ~/.aws/credentials
```

### Error: "NoSuchBucket"

**Solution:** Create the S3 bucket
```bash
aws s3 mb s3://nextdoor-images --region us-east-1
```

### Error: "403 Forbidden" on confirm

**Solution:** This happens when `get_current_user()` generates different UUIDs. The mock user is now fixed to `"1234"` in the code. For production, implement proper JWT authentication.

### Error: "type 'list' is not supported" (SQLite)

**Solution:** Already fixed - `media_urls` are stored as JSON strings using `json.dumps()`

### Connection timeout

**Solution:** Check that:
1. API server is running on port 8000
2. AWS credentials are valid
3. S3 bucket exists and is accessible

## 🔒 Security Considerations

### Current Implementation (Development)

- Mock authentication (fixed user ID)
- Presigned URLs expire in 15 minutes
- File size and type validation
- No public bucket access

### Production Recommendations

1. **Implement JWT Authentication**
   ```python
   def get_current_user(credentials: HTTPAuthorizationCredentials):
       token = credentials.credentials
       payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
       return payload
   ```

2. **Add Rate Limiting**
   ```python
   from slowapi import Limiter
   limiter = Limiter(key_func=get_remote_address)
   
   @app.post("/api/v1/posts/upload-urls")
   @limiter.limit("10/minute")
   async def request_upload_urls(...):
       ...
   ```

3. **Use CloudFront CDN**
   - Update `PUBLIC_IMAGE_URL` to CloudFront distribution
   - Enable caching for better performance
   - Add signed URLs for private content

4. **Implement Content Moderation**
   - Use AWS Rekognition for image analysis
   - Detect inappropriate content before publishing

5. **Add Neighborhood Authorization**
   - Verify user membership before allowing posts
   - Implement proper access control

## 🚧 Future Enhancements

- [ ] Implement JWT authentication
- [ ] Add image compression/resizing
- [ ] Support video uploads
- [ ] Add CloudFront CDN integration
- [ ] Implement content moderation
- [ ] Add post editing and deletion
- [ ] Create feed fan-out service
- [ ] Add real-time notifications
- [ ] Implement rate limiting
- [ ] Add monitoring and logging
- [ ] Migrate to PostgreSQL for production
- [ ] Add automated cleanup of expired pending uploads
- [ ] Implement retry logic for failed uploads
- [ ] Add image thumbnails generation

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 👨‍💻 Authors

- Initial implementation for Nextdoor-style post creation system

## 🙏 Acknowledgments

- Inspired by production systems at Instagram, Facebook, and Nextdoor
- Built with FastAPI, SQLAlchemy, and AWS SDK
- Uses presigned URL pattern from AWS best practices

---

**Note:** This is a demonstration/learning project. For production use, implement proper authentication, monitoring, error handling, and security measures.