# client.py
"""
Simple client to call the Nextdoor Post API
"""

import requests
import argparse
import os
import sys
from pathlib import Path
from typing import List, Dict

class NextdoorAPIClient:
    """Client for calling Nextdoor Post API endpoints"""
    
    def __init__(self, base_url: str, auth_token: str):
        """
        Initialize API client
        
        Args:
            base_url: Base URL where api.py is running (e.g., http://localhost:8000)
            auth_token: JWT authentication token
        """
        self.base_url = base_url.rstrip('/')
        self.headers = {
            "Authorization": f"Bearer {auth_token}",
            "Content-Type": "application/json"
        }
    
    def create_post(
        self,
        neighborhood_id: str,
        title: str,
        content: str,
        category: str,
        image_paths: List[str]
    ) -> Dict:
        """
        Complete flow to create a post with images
        
        Args:
            neighborhood_id: UUID of the neighborhood
            title: Post title
            content: Post content
            category: Post category
            image_paths: List of image file paths
            
        Returns:
            Dict with post information
        """
        print(f"\n{'='*60}")
        print(f"Creating Post: {title}")
        print(f"{'='*60}\n")
        
        # Step 1: Request upload URLs
        print("Step 1: Requesting upload URLs...")
        upload_response = self._request_upload_urls(
            neighborhood_id, title, content, category, image_paths
        )
        
        post_id = upload_response['post_id']
        upload_urls = upload_response['upload_urls']
        print(f"✅ Received upload URLs for post {post_id}\n")
        
        # Step 2: Upload images to S3
        print("Step 2: Uploading images to S3...")
        uploaded_files = self._upload_images(image_paths, upload_urls)
        print(f"✅ All {len(uploaded_files)} images uploaded\n")
        
        # Step 3: Confirm and publish post
        print("Step 3: Confirming and publishing post...")
        result = self._confirm_post(post_id, uploaded_files)
        print(f"✅ Post published successfully!\n")
        
        print(f"{'='*60}")
        print(f"Post ID: {result['post_id']}")
        print(f"Status: {result['status']}")
        print(f"Images: {len(result['media_urls'])}")
        print(f"{'='*60}\n")
        
        return result
    
    def _request_upload_urls(
        self,
        neighborhood_id: str,
        title: str,
        content: str,
        category: str,
        image_paths: List[str]
    ) -> Dict:
        """Call POST /api/v1/posts/upload-urls"""
        
        # Prepare file info from image paths
        files_info = []
        for idx, image_path in enumerate(image_paths):
            if not os.path.exists(image_path):
                raise FileNotFoundError(f"Image not found: {image_path}")
            
            file_size = os.path.getsize(image_path)
            file_name = os.path.basename(image_path)
            
            # Determine content type
            ext = Path(image_path).suffix.lower()
            content_types = {
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.png': 'image/png',
                '.gif': 'image/gif',
                '.webp': 'image/webp'
            }
            content_type = content_types.get(ext, 'image/jpeg')
            
            files_info.append({
                "name": file_name,
                "size": file_size,
                "type": content_type,
                "client_id": f"img_{idx + 1}"
            })
            print(f"   • {file_name} ({file_size / 1024:.1f} KB)")
        
        # Build request payload
        payload = {
            "neighborhood_id": neighborhood_id,
            "title": title,
            "content": content,
            "category": category,
            "files": files_info
        }
        
        # Make API call
        response = requests.post(
            f"{self.base_url}/api/v1/posts/upload-urls",
            headers=self.headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code != 200:
            raise Exception(f"API Error: {response.status_code} - {response.text}")
        
        return response.json()
    
    def _upload_images(
        self,
        image_paths: List[str],
        upload_urls: List[Dict]
    ) -> List[Dict]:
        """Upload images to S3 using pre-signed URLs"""
        
        uploaded_files = []
        
        for image_path, upload_info in zip(image_paths, upload_urls):
            file_name = os.path.basename(image_path)
            print(f"   Uploading {file_name}...", end=' ', flush=True)
            
            # Read image
            with open(image_path, 'rb') as f:
                file_data = f.read()
            
            # Determine content type
            ext = Path(image_path).suffix.lower()
            content_types = {
                '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg',
                '.png': 'image/png',
                '.gif': 'image/gif',
                '.webp': 'image/webp'
            }
            content_type = content_types.get(ext, 'image/jpeg')
            
            # Upload to S3
            response = requests.put(
                upload_info['upload_url'],
                data=file_data,
                headers={"Content-Type": content_type},
                timeout=60
            )
            
            if response.status_code != 200:
                raise Exception(f"S3 Upload failed: {response.status_code}")
            
            etag = response.headers.get('ETag', '').replace('"', '')
            
            uploaded_files.append({
                "file_id": upload_info['file_id'],
                "etag": etag
            })
            
            print("✅")
        
        return uploaded_files
    
    def _confirm_post(self, post_id: str, uploaded_files: List[Dict]) -> Dict:
        """Call POST /api/v1/posts/{post_id}/confirm"""
        
        payload = {
            "uploaded_files": uploaded_files
        }
        
        response = requests.post(
            f"{self.base_url}/api/v1/posts/{post_id}/confirm",
            headers=self.headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code != 200:
            raise Exception(f"API Error: {response.status_code} - {response.text}")
        
        return response.json()


def main():
    """Command line interface"""
    parser = argparse.ArgumentParser(
        description='Create a Nextdoor post with images via API',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python client.py --title "Lost Dog" --content "Found a dog" --category "lost_and_found" --images dog.jpg
  
  python client.py --title "Garage Sale" --content "Great deals!" --category "for_sale" --images item1.jpg item2.jpg item3.jpg
        """
    )
    
    # API settings
    parser.add_argument('--url', default='http://localhost:8000', help='API base URL')
    parser.add_argument('--token', default='your-jwt-token-here', help='JWT auth token')
    
    # Post data
    parser.add_argument('--neighborhood-id', default='550e8400-e29b-41d4-a716-446655440000', help='Neighborhood UUID')
    parser.add_argument('--title', required=True, help='Post title')
    parser.add_argument('--content', required=True, help='Post content')
    parser.add_argument('--category', required=True, 
                       choices=['general', 'lost_and_found', 'for_sale', 'recommendations', 'safety', 'events'],
                       help='Post category')
    parser.add_argument('--images', nargs='+', required=True, help='Image file paths')
    
    args = parser.parse_args()
    
    # Validate images
    for img in args.images:
        if not os.path.exists(img):
            print(f"❌ Error: Image not found: {img}")
            sys.exit(1)
    
    # Create client and call API
    try:
        client = NextdoorAPIClient(base_url=args.url, auth_token=args.token)
        
        result = client.create_post(
            neighborhood_id=args.neighborhood_id,
            title=args.title,
            content=args.content,
            category=args.category,
            image_paths=args.images
        )
        
        print("Success! Post created.")
        sys.exit(0)
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()