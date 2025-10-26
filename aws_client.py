# aws_client.py
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from config import settings

class S3Client:
    def __init__(self):
        """Initialize S3 client with configuration"""
        self.config = Config(
            region_name=settings.AWS_REGION,
            signature_version='s3v4',
            retries={
                'max_attempts': 3,
                'mode': 'standard'
            }
        )
        
        self.client = boto3.client('s3', config=self.config)
        
        self.bucket_name = settings.S3_BUCKET_NAME
    
    def generate_presigned_upload_url(
        self, 
        s3_key: str, 
        content_type: str,
        content_length: int,
        expires_in: int = 900
    ) -> str:
        """Generate a pre-signed URL for uploading a file to S3"""
        try:
            url = self.client.generate_presigned_url(
                ClientMethod='put_object',
                Params={
                    'Bucket': self.bucket_name,
                    'Key': s3_key,
                    'ContentType': content_type,
                    'ContentLength': content_length,
                },
                ExpiresIn=expires_in,
                HttpMethod='PUT'
            )
            return url
        except ClientError as e:
            raise Exception(f"Error generating pre-signed URL: {str(e)}")
    
    def check_object_exists(self, s3_key: str) -> bool:
        """Check if an object exists in S3"""
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=s3_key)
            return True
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                return False
            raise
    
    def get_object_size(self, s3_key: str) -> int:
        """Get the size of an S3 object"""
        try:
            response = self.client.head_object(
                Bucket=self.bucket_name, 
                Key=s3_key
            )
            return response['ContentLength']
        except ClientError as e:
            raise Exception(f"Error getting object size: {str(e)}")
    
    def delete_object(self, s3_key: str) -> bool:
        """Delete an object from S3"""
        try:
            self.client.delete_object(Bucket=self.bucket_name, Key=s3_key)
            return True
        except ClientError as e:
            raise Exception(f"Error deleting object: {str(e)}")

# Create singleton instance
s3_client = S3Client()