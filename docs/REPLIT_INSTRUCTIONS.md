# ViewerDBX Replit Integration Guide
## Data Extraction & Analysis Layer

**Version:** 23.20 | **Last Updated:** 2026-01-17 | **Status:** PRODUCTION

---

## PRODUCTION WORKER (LIVE)

```
https://viewerdbx-api.roy-410.workers.dev
```

Set this in your Replit Secrets:
```
CF_WORKER_URL=https://viewerdbx-api.roy-410.workers.dev
```

---

## 1. OVERVIEW

Your Replit application serves as a **data extraction and analysis layer** sitting on top of the ViewerDBX platform. ViewerDBX provides:

- **765,862 titles** with 1,711 attributes per title
- **182M normalized view records** (Star Schema - 4 columns)
- **3-model GPU ensemble** predictions (XGBoost, CatBoost, cuML RF)
- **18 countries** and **48 streaming platforms**
- **978 studios** with classifications

The Replit layer provides lightweight API access to this data via the Cloudflare Worker.

---

## 2. ARCHITECTURE

```
┌─────────────────────────────────────────────────────────────┐
│                     REPLIT APPLICATION                       │
│              (Data Extraction & Analysis Layer)              │
├─────────────────────────────────────────────────────────────┤
│  REST API  │  Query Engine  │  Analytics  │  Visualizations │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                   CLOUDFLARE R2 / CDN                        │
│         (Static Data Files - Parquet + JSON)                 │
├─────────────────────────────────────────────────────────────┤
│  BFD Sample  │  Star Schema  │  Components  │  Lookups      │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    VIEWERDBX PLATFORM                        │
│            (GPU-Accelerated ML & Data Processing)            │
├─────────────────────────────────────────────────────────────┤
│  FC-ALGO-80  │  MAPIE  │  Abstract  │  Money Engine         │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. DATA FILES ON CLOUDFLARE R2

### 3.1 Core Data Files (V23.20)

| File | Description | Size | URL |
|------|-------------|------|-----|
| `BFD_V23.20.parquet` | Full title database (765K titles) | 4.3 GB | `/files/data/BFD_V23.20.parquet` |
| `BFD_Star_Schema_V23.20.parquet` | Normalized views (182M rows, 4 cols) | 257 MB | `/files/data/BFD_Star_Schema_V23.20.parquet` |
| `BFD_SAMPLE_10K.parquet` | Sample for testing (10K titles) | 400 KB | `/files/data/BFD_SAMPLE_10K.parquet` |

**DEPRECATED:** Do NOT use `Cranberry_*` prefixed files - those are V19.x legacy.

### 3.2 Component Files (JSON)

All located in `/Components/` directory:

| File | Purpose |
|------|---------|
| `country_viewership_weights_2025.json` | Country allocation percentages |
| `platform_weights_by_country.json` | Platform splits per country |
| `studio_master_list.json` | 978 studios with classifications |
| `genre_decay_parameters.json` | 21 genre decay curves |
| `content_type_mappings.json` | Movie/Series/Special classifications |

---

## 4. REPLIT APP STRUCTURE

### 4.1 Recommended Directory Layout

```
viewerdbx-replit/
├── main.py                 # FastAPI application entry
├── requirements.txt        # Python dependencies
├── .replit                 # Replit configuration
├── replit.nix              # Nix packages
│
├── api/
│   ├── __init__.py
│   ├── routes/
│   │   ├── titles.py       # Title lookup endpoints
│   │   ├── views.py        # View data endpoints
│   │   ├── analytics.py    # Analysis endpoints
│   │   └── platforms.py    # Platform data endpoints
│   └── models/
│       ├── title.py        # Pydantic models
│       └── response.py     # Response schemas
│
├── data/
│   ├── loader.py           # Data loading utilities
│   └── cache.py            # Caching layer
│
├── config/
│   ├── settings.py         # App configuration
│   └── cloudflare.py       # CF R2 credentials
│
└── static/
    └── sample_data/        # Local sample files for dev
```

### 4.2 requirements.txt

```
fastapi>=0.104.0
uvicorn>=0.24.0
pandas>=2.0.0
pyarrow>=14.0.0
polars>=0.19.0          # Faster alternative to pandas
httpx>=0.25.0           # Async HTTP client
boto3>=1.33.0           # For Cloudflare R2 (S3-compatible)
pydantic>=2.5.0
python-dotenv>=1.0.0
orjson>=3.9.0           # Fast JSON
cachetools>=5.3.0       # In-memory caching
```

---

## 5. CLOUDFLARE R2 INTEGRATION

### 5.1 Configuration

```python
# config/cloudflare.py
import os
from dotenv import load_dotenv

load_dotenv()

R2_CONFIG = {
    "endpoint_url": os.getenv("CF_R2_ENDPOINT"),  # https://<account_id>.r2.cloudflarestorage.com
    "aws_access_key_id": os.getenv("CF_R2_ACCESS_KEY"),
    "aws_secret_access_key": os.getenv("CF_R2_SECRET_KEY"),
    "bucket_name": os.getenv("CF_R2_BUCKET", "viewerdbx-data"),
}

# Public CDN URL for read-only access
CDN_BASE_URL = os.getenv("CF_CDN_URL", "https://data.viewerdbx.com")
```

### 5.2 Data Loader

```python
# data/loader.py
import polars as pl
import httpx
from functools import lru_cache
from config.cloudflare import CDN_BASE_URL

class ViewerDBXLoader:
    """Load ViewerDBX data from Cloudflare."""

    def __init__(self):
        self.base_url = CDN_BASE_URL
        self._cache = {}

    @lru_cache(maxsize=1)
    def load_bfd_sample(self) -> pl.DataFrame:
        """Load 10K sample BFD for development."""
        url = f"{self.base_url}/Cranberry_BFD_SAMPLE_10K.parquet"
        return pl.read_parquet(url)

    def load_star_schema(self, fc_uid: str = None) -> pl.DataFrame:
        """Load Star Schema, optionally filtered by title."""
        url = f"{self.base_url}/Cranberry_Star_Schema_V19.82.parquet"
        df = pl.read_parquet(url)
        if fc_uid:
            df = df.filter(pl.col("fc_uid") == fc_uid)
        return df

    def load_component(self, name: str) -> dict:
        """Load a component JSON file."""
        url = f"{self.base_url}/Components/{name}.json"
        response = httpx.get(url)
        return response.json()

    def get_title(self, fc_uid: str) -> dict:
        """Get a single title by fc_uid."""
        df = self.load_bfd_sample()
        result = df.filter(pl.col("fc_uid") == fc_uid)
        if len(result) == 0:
            return None
        return result.to_dicts()[0]

# Singleton instance
loader = ViewerDBXLoader()
```

---

## 6. API ENDPOINTS

### 6.1 Main Application

```python
# main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routes import titles, views, analytics, platforms

app = FastAPI(
    title="ViewerDBX API",
    description="Data Extraction & Analysis Layer for ViewerDBX Platform",
    version="19.82",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(titles.router, prefix="/api/v1/titles", tags=["Titles"])
app.include_router(views.router, prefix="/api/v1/views", tags=["Views"])
app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["Analytics"])
app.include_router(platforms.router, prefix="/api/v1/platforms", tags=["Platforms"])

@app.get("/")
async def health():
    return {
        "status": "healthy",
        "platform": "ViewerDBX",
        "version": "19.82",
        "database": {
            "bfd_titles": 768641,
            "star_schema_rows": 211000000,
            "countries": 18,
            "platforms": 48
        }
    }
```

### 6.2 Title Endpoints

```python
# api/routes/titles.py
from fastapi import APIRouter, HTTPException, Query
from data.loader import loader

router = APIRouter()

@router.get("/{fc_uid}")
async def get_title(fc_uid: str):
    """Get title details by fc_uid (IMDB ID format: tt1234567)."""
    title = loader.get_title(fc_uid)
    if not title:
        raise HTTPException(status_code=404, detail="Title not found")
    return title

@router.get("/search/")
async def search_titles(
    q: str = Query(..., min_length=2),
    limit: int = Query(20, le=100)
):
    """Search titles by name."""
    df = loader.load_bfd_sample()
    results = df.filter(
        pl.col("title").str.to_lowercase().str.contains(q.lower())
    ).head(limit)
    return {"results": results.to_dicts(), "count": len(results)}

@router.get("/")
async def list_titles(
    genre: str = None,
    content_type: str = None,
    platform: str = None,
    limit: int = Query(50, le=500),
    offset: int = 0
):
    """List titles with optional filters."""
    df = loader.load_bfd_sample()

    if genre:
        df = df.filter(pl.col("genres").str.contains(genre))
    if content_type:
        df = df.filter(pl.col("content_type") == content_type)

    results = df.slice(offset, limit)
    return {
        "results": results.to_dicts(),
        "total": len(df),
        "limit": limit,
        "offset": offset
    }
```

### 6.3 Views Endpoints

```python
# api/routes/views.py
from fastapi import APIRouter, Query
from data.loader import loader

router = APIRouter()

@router.get("/{fc_uid}")
async def get_title_views(fc_uid: str):
    """Get all view data for a title across countries and platforms."""
    star = loader.load_star_schema(fc_uid=fc_uid)

    if len(star) == 0:
        return {"fc_uid": fc_uid, "views": [], "total": 0}

    return {
        "fc_uid": fc_uid,
        "views": star.to_dicts(),
        "total": star["views"].sum(),
        "countries": star["country"].n_unique(),
        "platforms": star["platform"].n_unique()
    }

@router.get("/{fc_uid}/by-country")
async def get_views_by_country(fc_uid: str):
    """Get views aggregated by country."""
    star = loader.load_star_schema(fc_uid=fc_uid)

    aggregated = star.group_by("country").agg(
        pl.col("views").sum().alias("total_views"),
        pl.col("platform").n_unique().alias("platform_count")
    ).sort("total_views", descending=True)

    return {"fc_uid": fc_uid, "by_country": aggregated.to_dicts()}

@router.get("/{fc_uid}/by-platform")
async def get_views_by_platform(fc_uid: str):
    """Get views aggregated by platform."""
    star = loader.load_star_schema(fc_uid=fc_uid)

    aggregated = star.group_by("platform").agg(
        pl.col("views").sum().alias("total_views"),
        pl.col("country").n_unique().alias("country_count")
    ).sort("total_views", descending=True)

    return {"fc_uid": fc_uid, "by_platform": aggregated.to_dicts()}
```

### 6.4 Analytics Endpoints

```python
# api/routes/analytics.py
from fastapi import APIRouter, Query
from data.loader import loader

router = APIRouter()

@router.get("/top-titles")
async def get_top_titles(
    country: str = None,
    platform: str = None,
    genre: str = None,
    limit: int = Query(10, le=100)
):
    """Get top titles by computed views."""
    df = loader.load_bfd_sample()

    if genre:
        df = df.filter(pl.col("genres").str.contains(genre))

    top = df.sort("views_computed", descending=True).head(limit)

    return {
        "top_titles": top.select([
            "fc_uid", "title", "content_type", "genres",
            "views_computed", "studio_canonical"
        ]).to_dicts()
    }

@router.get("/platform-share")
async def get_platform_share(country: str = "US"):
    """Get platform market share for a country."""
    weights = loader.load_component("platform_weights_by_country")

    if country not in weights:
        return {"error": f"Country {country} not found"}

    return {
        "country": country,
        "platforms": weights[country]
    }

@router.get("/country-weights")
async def get_country_weights():
    """Get viewership weight distribution by country."""
    weights = loader.load_component("country_viewership_weights_2025")
    return {"countries": weights}

@router.get("/genre-distribution")
async def get_genre_distribution():
    """Get content distribution by genre."""
    df = loader.load_bfd_sample()

    # Explode genres and count
    genre_counts = df.select("genres").to_series().str.split(",").explode().value_counts()

    return {"genres": genre_counts.to_dicts()}
```

### 6.5 Platform Endpoints

```python
# api/routes/platforms.py
from fastapi import APIRouter

router = APIRouter()

SUPPORTED_PLATFORMS = [
    "Netflix", "Prime Video", "Disney+", "Max", "Apple TV+",
    "Hulu", "Peacock", "Paramount+", "Tubi", "Pluto TV",
    "Crunchyroll", "Discovery+", "Starz", "BritBox", "MUBI", "Shudder"
]

SUPPORTED_COUNTRIES = [
    "US", "GB", "CA", "AU", "DE", "FR", "JP", "BR", "MX", "IN",
    "KR", "ES", "IT", "NL", "SE", "PL", "AR", "CN"
]

@router.get("/")
async def list_platforms():
    """List all supported streaming platforms."""
    return {"platforms": SUPPORTED_PLATFORMS, "count": len(SUPPORTED_PLATFORMS)}

@router.get("/countries")
async def list_countries():
    """List all supported countries."""
    return {"countries": SUPPORTED_COUNTRIES, "count": len(SUPPORTED_COUNTRIES)}

@router.get("/{platform}/titles")
async def get_platform_titles(platform: str, limit: int = 50):
    """Get titles available on a specific platform."""
    from data.loader import loader

    star = loader.load_star_schema()
    fc_uids = star.filter(pl.col("platform") == platform)["fc_uid"].unique()

    bfd = loader.load_bfd_sample()
    titles = bfd.filter(pl.col("fc_uid").is_in(fc_uids)).head(limit)

    return {
        "platform": platform,
        "titles": titles.select(["fc_uid", "title", "content_type", "genres"]).to_dicts()
    }
```

---

## 7. KEY CONCEPTS

### 7.1 Data Model

**BFD (Big Format Database):**
- One row per title (fc_uid is primary key)
- 1,727 columns including metadata, scores, views, ML features
- `views_computed` = ML ensemble prediction (not actual views)

**Star Schema:**
- Normalized view distribution
- Schema: `fc_uid | country | platform | views`
- ~275 rows per title (18 countries × ~15 platforms avg)

### 7.2 Key Columns

| Column | Description | Example |
|--------|-------------|---------|
| `fc_uid` | Primary key (IMDB format) | `tt0068646` |
| `title` | Display title | `The Godfather` |
| `content_type` | movie/series/special | `movie` |
| `genres` | Comma-separated | `Crime,Drama` |
| `views_computed` | ML predicted views | `45678901` |
| `studio_canonical` | Normalized studio | `Paramount Pictures` |
| `release_date` | ISO date | `1972-03-24` |

### 7.3 Terminology Rules

**CRITICAL:** Never use these terms in responses:

| Banned | Use Instead |
|--------|-------------|
| SYNTHETIC | COMPUTED |
| PREDICTED | COMPUTED |
| ESTIMATED | COMPUTED |

All view numbers are **COMPUTED** by the ML ensemble, not actual viewership data.

---

## 8. CACHING STRATEGY

```python
# data/cache.py
from cachetools import TTLCache
from functools import wraps
import hashlib

# Cache configuration
CACHE_TTL = 3600  # 1 hour
CACHE_MAXSIZE = 1000

_cache = TTLCache(maxsize=CACHE_MAXSIZE, ttl=CACHE_TTL)

def cached(func):
    """Decorator for caching function results."""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        # Create cache key from function name and arguments
        key_data = f"{func.__name__}:{args}:{sorted(kwargs.items())}"
        cache_key = hashlib.md5(key_data.encode()).hexdigest()

        if cache_key in _cache:
            return _cache[cache_key]

        result = await func(*args, **kwargs)
        _cache[cache_key] = result
        return result

    return wrapper
```

---

## 9. ERROR HANDLING

```python
# api/models/response.py
from pydantic import BaseModel
from typing import Optional, Any

class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
    code: int

class SuccessResponse(BaseModel):
    data: Any
    meta: Optional[dict] = None

# Usage in routes
from fastapi import HTTPException

# Title not found
raise HTTPException(status_code=404, detail="Title not found in database")

# Invalid parameter
raise HTTPException(status_code=400, detail="Invalid genre filter")

# Rate limited
raise HTTPException(status_code=429, detail="Rate limit exceeded")
```

---

## 10. DEPLOYMENT

### 10.1 Replit Configuration

**.replit file:**
```toml
run = "uvicorn main:app --host 0.0.0.0 --port 8080"
entrypoint = "main.py"

[nix]
channel = "stable-23_11"

[env]
PYTHONPATH = "${REPL_HOME}"

[deployment]
run = ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port 8080"]
```

**replit.nix:**
```nix
{ pkgs }: {
  deps = [
    pkgs.python311
    pkgs.python311Packages.pip
  ];
}
```

### 10.2 Environment Variables

Set these in Replit Secrets:

```
CF_R2_ENDPOINT=https://<account_id>.r2.cloudflarestorage.com
CF_R2_ACCESS_KEY=<your_access_key>
CF_R2_SECRET_KEY=<your_secret_key>
CF_R2_BUCKET=viewerdbx-data
CF_CDN_URL=https://data.viewerdbx.com
```

### 10.3 Startup Script

```python
# Run on startup to verify connectivity
import httpx

def verify_cloudflare_connection():
    try:
        response = httpx.head(f"{CDN_BASE_URL}/health.json", timeout=5)
        return response.status_code == 200
    except:
        return False

if not verify_cloudflare_connection():
    print("WARNING: Cannot connect to Cloudflare CDN")
```

---

## 11. USAGE EXAMPLES

### 11.1 cURL Examples

```bash
# Health check
curl https://your-replit-app.repl.co/

# Get title details
curl https://your-replit-app.repl.co/api/v1/titles/tt0068646

# Search titles
curl "https://your-replit-app.repl.co/api/v1/titles/search/?q=godfather&limit=10"

# Get views breakdown
curl https://your-replit-app.repl.co/api/v1/views/tt0068646/by-country

# Top titles by genre
curl "https://your-replit-app.repl.co/api/v1/analytics/top-titles?genre=Drama&limit=20"

# Platform market share
curl "https://your-replit-app.repl.co/api/v1/analytics/platform-share?country=US"
```

### 11.2 Python Client Example

```python
import httpx

BASE_URL = "https://your-replit-app.repl.co/api/v1"

async def get_title_analysis(fc_uid: str):
    async with httpx.AsyncClient() as client:
        # Get title details
        title = await client.get(f"{BASE_URL}/titles/{fc_uid}")

        # Get view distribution
        views = await client.get(f"{BASE_URL}/views/{fc_uid}/by-country")

        return {
            "title": title.json(),
            "views": views.json()
        }
```

---

## 12. RATE LIMITING

Implement rate limiting to protect the API:

```python
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.get("/api/v1/titles/{fc_uid}")
@limiter.limit("100/minute")
async def get_title(request: Request, fc_uid: str):
    ...
```

---

## 13. MONITORING

Add basic monitoring endpoints:

```python
@app.get("/metrics")
async def metrics():
    return {
        "requests_total": request_counter,
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
        "data_version": "19.82",
        "uptime_seconds": time.time() - start_time
    }
```

---

## 14. QUICK REFERENCE

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Health check |
| `/api/v1/titles/{fc_uid}` | GET | Get title by ID |
| `/api/v1/titles/search/` | GET | Search titles |
| `/api/v1/views/{fc_uid}` | GET | Get all views for title |
| `/api/v1/views/{fc_uid}/by-country` | GET | Views by country |
| `/api/v1/views/{fc_uid}/by-platform` | GET | Views by platform |
| `/api/v1/analytics/top-titles` | GET | Top titles ranking |
| `/api/v1/analytics/platform-share` | GET | Platform market share |
| `/api/v1/platforms/` | GET | List all platforms |
| `/api/v1/platforms/countries` | GET | List all countries |

---

## 15. SUPPORT

- **Platform Documentation:** See `CLAUDE.md` in the ViewerDBX root
- **API Specification:** Available at `/docs` (Swagger UI)
- **Data Schema:** See `Schema/SCHEMA_V19.82.json`

---

**ViewerDBX Platform** | Version 19.82 | GPU-Accelerated Streaming Analytics
