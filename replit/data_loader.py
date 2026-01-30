"""
ViewerDBX Data Loader for Replit
Optimized data loading from Cloudflare Worker or R2

Usage:
    from data_loader import loader

    # Load sample data (fast)
    df = loader.load_sample()

    # Load full BFD (large, use with caution)
    df = loader.load_bfd(columns=['fc_uid', 'title', 'views_computed'])

    # Load studios (cached)
    studios = await loader.get_studios()
"""

import io
import json
from functools import lru_cache
from typing import List, Optional, Dict, Any

try:
    import polars as pl
    HAS_POLARS = True
except ImportError:
    import pandas as pd
    HAS_POLARS = False
    print("Warning: polars not installed, using pandas (slower)")

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    import requests
    HAS_HTTPX = False

from config import settings


class ViewerDBXLoader:
    """
    Optimized data loader for ViewerDBX

    Supports two modes:
    1. Worker API (recommended) - uses Cloudflare Worker as proxy
    2. Direct R2 - uses boto3 to access R2 directly
    """

    def __init__(self):
        self.worker_url = settings.CF_WORKER_URL
        self._r2_client = None
        self._cache: Dict[str, Any] = {}

    @property
    def r2_client(self):
        """Lazy-load R2 client"""
        if self._r2_client is None and settings.has_r2_credentials:
            self._r2_client = settings.get_r2_client()
        return self._r2_client

    # =========================================================================
    # HTTP HELPERS
    # =========================================================================

    def _get_json(self, url: str) -> Dict:
        """Fetch JSON from URL"""
        if HAS_HTTPX:
            response = httpx.get(url, timeout=30.0)
            response.raise_for_status()
            return response.json()
        else:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            return response.json()

    def _get_bytes(self, url: str) -> bytes:
        """Fetch binary data from URL"""
        if HAS_HTTPX:
            response = httpx.get(url, timeout=120.0)
            response.raise_for_status()
            return response.content
        else:
            response = requests.get(url, timeout=120)
            response.raise_for_status()
            return response.content

    # =========================================================================
    # PARQUET LOADING
    # =========================================================================

    def _read_parquet(self, data: bytes, columns: Optional[List[str]] = None):
        """Read parquet from bytes"""
        if HAS_POLARS:
            if columns:
                return pl.read_parquet(io.BytesIO(data), columns=columns)
            return pl.read_parquet(io.BytesIO(data))
        else:
            if columns:
                return pd.read_parquet(io.BytesIO(data), columns=columns)
            return pd.read_parquet(io.BytesIO(data))

    def load_parquet_from_worker(self, file_path: str, columns: Optional[List[str]] = None):
        """Load parquet file via Worker"""
        url = f"{self.worker_url}/files/{file_path}"
        data = self._get_bytes(url)
        return self._read_parquet(data, columns)

    def load_parquet_from_r2(self, file_path: str, columns: Optional[List[str]] = None):
        """Load parquet file directly from R2"""
        response = self.r2_client.get_object(
            Bucket=settings.CF_R2_BUCKET,
            Key=file_path
        )
        data = response['Body'].read()
        return self._read_parquet(data, columns)

    # =========================================================================
    # PUBLIC API
    # =========================================================================

    @lru_cache(maxsize=1)
    def load_sample(self):
        """Load 10K sample BFD (fast, for development)"""
        if settings.has_worker:
            return self.load_parquet_from_worker(settings.SAMPLE_FILE)
        elif settings.has_r2_credentials:
            return self.load_parquet_from_r2(settings.SAMPLE_FILE)
        else:
            raise ValueError("No data source configured")

    def load_bfd(self, columns: Optional[List[str]] = None):
        """
        Load full BFD database

        WARNING: This is ~3.6GB. Always specify columns to reduce memory.

        Args:
            columns: List of columns to load (highly recommended)

        Example:
            df = loader.load_bfd(columns=['fc_uid', 'title', 'genres', 'views_computed'])
        """
        if settings.has_worker:
            return self.load_parquet_from_worker(settings.BFD_FILE, columns)
        elif settings.has_r2_credentials:
            return self.load_parquet_from_r2(settings.BFD_FILE, columns)
        else:
            raise ValueError("No data source configured")

    def load_star_schema(self, fc_uid: Optional[str] = None):
        """
        Load Star Schema

        WARNING: This is 182M rows. Consider filtering by fc_uid.

        Args:
            fc_uid: Optional filter by title ID
        """
        if settings.has_worker:
            df = self.load_parquet_from_worker(settings.STAR_FILE)
        elif settings.has_r2_credentials:
            df = self.load_parquet_from_r2(settings.STAR_FILE)
        else:
            raise ValueError("No data source configured")

        if fc_uid:
            if HAS_POLARS:
                df = df.filter(pl.col("fc_uid") == fc_uid)
            else:
                df = df[df["fc_uid"] == fc_uid]

        return df

    def get_studios(self) -> Dict:
        """Get studio master list (cached)"""
        cache_key = "studios"
        if cache_key in self._cache:
            return self._cache[cache_key]

        if settings.has_worker:
            url = f"{self.worker_url}/api/v1/studios"
            data = self._get_json(url)
        elif settings.has_r2_credentials:
            response = self.r2_client.get_object(
                Bucket=settings.CF_R2_BUCKET,
                Key="components/master_studios_production_companies.json"
            )
            data = json.loads(response['Body'].read().decode('utf-8'))
        else:
            raise ValueError("No data source configured")

        self._cache[cache_key] = data
        return data

    def get_studio_names(self) -> List[str]:
        """Get flat list of studio names for autocomplete"""
        data = self.get_studios()
        names = []
        for tier in ['global_major_studios', 'global_super_indies',
                     'regional_broadcasters', 'production_companies']:
            if tier in data:
                for studio in data[tier]:
                    name = studio.get('name', studio.get('studio_name', ''))
                    if name:
                        names.append(name)
        return names

    def get_countries(self) -> Dict:
        """Get country viewership weights"""
        if settings.has_worker:
            url = f"{self.worker_url}/api/v1/countries"
            return self._get_json(url)
        elif settings.has_r2_credentials:
            response = self.r2_client.get_object(
                Bucket=settings.CF_R2_BUCKET,
                Key="components/country_viewership_weights_2025.json"
            )
            return json.loads(response['Body'].read().decode('utf-8'))
        else:
            raise ValueError("No data source configured")

    def get_platforms(self) -> Dict:
        """Get platform allocation weights"""
        if settings.has_worker:
            url = f"{self.worker_url}/api/v1/platforms"
            return self._get_json(url)
        elif settings.has_r2_credentials:
            response = self.r2_client.get_object(
                Bucket=settings.CF_R2_BUCKET,
                Key="components/platform_allocation_weights.json"
            )
            return json.loads(response['Body'].read().decode('utf-8'))
        else:
            raise ValueError("No data source configured")

    def get_title(self, fc_uid: str) -> Optional[Dict]:
        """Get a single title by fc_uid"""
        df = self.load_sample()
        if HAS_POLARS:
            result = df.filter(pl.col("fc_uid") == fc_uid)
            if len(result) == 0:
                return None
            return result.to_dicts()[0]
        else:
            result = df[df["fc_uid"] == fc_uid]
            if len(result) == 0:
                return None
            return result.to_dict(orient="records")[0]

    def health_check(self) -> Dict:
        """Check connection status"""
        status = {
            "worker_configured": settings.has_worker,
            "r2_configured": settings.has_r2_credentials,
            "worker_url": settings.CF_WORKER_URL or None,
            "r2_bucket": settings.CF_R2_BUCKET,
        }

        if settings.has_worker:
            try:
                response = self._get_json(self.worker_url)
                status["worker_status"] = "healthy"
                status["worker_response"] = response
            except Exception as e:
                status["worker_status"] = f"error: {e}"

        return status


# Singleton instance
loader = ViewerDBXLoader()


# Quick test
if __name__ == "__main__":
    print("ViewerDBX Data Loader")
    print("=" * 40)
    print(json.dumps(loader.health_check(), indent=2))
