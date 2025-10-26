# config.py
import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # AWS Configuration
    AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_REGION: str = "us-east-1"
    S3_BUCKET_NAME: str = "nextdoor-images"
    
    # CDN Configuration - Use S3 URL for development
    @property
    def PUBLIC_IMAGE_URL(self) -> str:
        """
        Returns the base URL for accessing uploaded images.
        Uses S3 direct URL
        """
        return f"https://{self.S3_BUCKET_NAME}.s3.{self.AWS_REGION}.amazonaws.com"
    
    # Upload Configuration
    PRESIGNED_URL_EXPIRY: int = 900  # 15 minutes
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    MAX_TOTAL_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_IMAGE_TYPES: list = ["image/jpeg", "image/png", "image/webp", "image/gif"]
    MAX_IMAGES_PER_POST: int = 10
    
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./nextdoor.db")
    
    class Config:
        env_file = ".env"

settings = Settings()