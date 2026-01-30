"""
ViewerDBX Replit Configuration
Loads settings from environment variables with sensible defaults

Usage:
    from config import settings

    # Access worker URL
    url = f"{settings.CF_WORKER_URL}/api/v1/studios"

    # Or direct R2 access
    client = settings.get_r2_client()
"""

import os
from dataclasses import dataclass
from typing import Optional
from functools import lru_cache

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv not required if using Replit Secrets


@dataclass
class Settings:
    """Application settings loaded from environment"""

    # Cloudflare Worker API
    CF_WORKER_URL: str = os.getenv("CF_WORKER_URL", "")

    # R2 Direct Access
    CF_R2_ENDPOINT: str = os.getenv("CF_R2_ENDPOINT", "https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com")
    CF_R2_ACCESS_KEY: str = os.getenv("CF_R2_ACCESS_KEY", "")
    CF_R2_SECRET_KEY: str = os.getenv("CF_R2_SECRET_KEY", "")
    CF_R2_BUCKET: str = os.getenv("CF_R2_BUCKET", "viewerdbx-data")

    # Application
    APP_ENV: str = os.getenv("APP_ENV", "development")
    API_VERSION: str = os.getenv("API_VERSION", "27.54")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # Cache
    CACHE_TTL_DATA: int = int(os.getenv("CACHE_TTL_DATA", "3600"))
    CACHE_TTL_JSON: int = int(os.getenv("CACHE_TTL_JSON", "300"))

    # Database files
    BFD_FILE: str = os.getenv("BFD_FILE", "data/BFD_V27.54.parquet")
    STAR_FILE: str = os.getenv("STAR_FILE", "data/BFD_Star_Schema_V27.54.parquet")
    SAMPLE_FILE: str = os.getenv("SAMPLE_FILE", "data/BFD_SAMPLE_10K.parquet")

    @property
    def has_worker(self) -> bool:
        """Check if Worker URL is configured"""
        return bool(self.CF_WORKER_URL)

    @property
    def has_r2_credentials(self) -> bool:
        """Check if R2 credentials are configured"""
        return bool(self.CF_R2_ACCESS_KEY and self.CF_R2_SECRET_KEY)

    def get_r2_client(self):
        """Get boto3 S3 client configured for R2"""
        import boto3
        from botocore.config import Config

        return boto3.client(
            's3',
            endpoint_url=self.CF_R2_ENDPOINT,
            aws_access_key_id=self.CF_R2_ACCESS_KEY,
            aws_secret_access_key=self.CF_R2_SECRET_KEY,
            config=Config(
                signature_version='s3v4',
                retries={'max_attempts': 3, 'mode': 'adaptive'}
            ),
            region_name='auto'
        )

    def get_file_url(self, file_path: str) -> str:
        """Get URL for a file (via Worker or direct)"""
        if self.has_worker:
            return f"{self.CF_WORKER_URL}/files/{file_path}"
        else:
            # Direct R2 URL (requires public bucket or signed URL)
            return f"{self.CF_R2_ENDPOINT}/{self.CF_R2_BUCKET}/{file_path}"

    def get_api_url(self, endpoint: str) -> str:
        """Get API endpoint URL"""
        if self.has_worker:
            return f"{self.CF_WORKER_URL}/api/v1/{endpoint}"
        raise ValueError("Worker URL not configured - set CF_WORKER_URL")


# Singleton instance
@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


# Quick validation
if __name__ == "__main__":
    print("ViewerDBX Configuration")
    print("=" * 40)
    print(f"Environment:    {settings.APP_ENV}")
    print(f"API Version:    {settings.API_VERSION}")
    print(f"Worker URL:     {settings.CF_WORKER_URL or '(not set)'}")
    print(f"R2 Endpoint:    {settings.CF_R2_ENDPOINT}")
    print(f"R2 Bucket:      {settings.CF_R2_BUCKET}")
    print(f"Has Worker:     {settings.has_worker}")
    print(f"Has R2 Creds:   {settings.has_r2_credentials}")
    print()
    print("File URLs:")
    print(f"  BFD:    {settings.get_file_url(settings.BFD_FILE)}")
    print(f"  Star:   {settings.get_file_url(settings.STAR_FILE)}")
    print(f"  Sample: {settings.get_file_url(settings.SAMPLE_FILE)}")
