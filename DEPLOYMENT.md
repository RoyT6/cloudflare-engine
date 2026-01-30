# ViewerDBX Cloudflare Deployment Guide
## Complete Setup for R2 + Worker + Replit Integration

**Version:** 23.20 | **Created:** 2026-01-17

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              USER REQUESTS                                   │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         REPLIT APPLICATION                                   │
│                    (viewerdbx-replit.repl.co)                               │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │ FastAPI     │  │ data_loader │  │ config.py   │  │ Polars      │        │
│  │ Endpoints   │  │ .py         │  │             │  │ DataFrames  │        │
│  └──────┬──────┘  └──────┬──────┘  └─────────────┘  └─────────────┘        │
└─────────┼────────────────┼──────────────────────────────────────────────────┘
          │                │
          ▼                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      CLOUDFLARE WORKER                                       │
│               (viewerdbx-api.workers.dev)                                   │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │ /api/v1/*   │  │ /files/*    │  │ Edge Cache  │  │ CORS        │        │
│  │ REST API    │  │ File Proxy  │  │ (1hr TTL)   │  │ Headers     │        │
│  └──────┬──────┘  └──────┬──────┘  └─────────────┘  └─────────────┘        │
└─────────┼────────────────┼──────────────────────────────────────────────────┘
          │                │
          ▼                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       CLOUDFLARE R2                                          │
│  ┌─────────────────────────────────┐  ┌─────────────────────────────────┐   │
│  │     viewerdbx-data (PROD)       │  │     viewerdbx-backup (BACKUP)   │   │
│  │  data/BFD_V23.20.parquet        │  │  Full Downloads/ mirror         │   │
│  │  data/Star_Schema_V23.20.pq     │  │  Daily sync via r2_upload.py    │   │
│  │  components/*.json              │  │                                 │   │
│  │  schema/*.json                  │  │                                 │   │
│  └─────────────────────────────────┘  └─────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Prerequisites

1. **Cloudflare Account** with R2 enabled
2. **Wrangler CLI** installed: `npm install -g wrangler`
3. **WSL** with AWS CLI for R2 uploads
4. **Replit Account** for hosting the API

---

## Step 1: Verify R2 Credentials

Your R2 credentials (already configured):

```
Account ID:  410d8a36762e8080b6e63e29382c460b
Endpoint:    https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com
Access Key:  7c5480a741d3aa4534ea916d8247e733
Bucket:      viewerdbx-data (production)
             viewerdbx-backup (full backup)
```

---

## Step 2: Create Production R2 Bucket

```bash
cd C:\Users\RoyT6\Downloads\Cloudflare\scripts
python setup_r2.py
```

This will:
- List existing buckets
- Create `viewerdbx-data` bucket if needed
- Configure CORS (or provide dashboard instructions)

---

## Step 3: Sync Data to Production Bucket

```bash
cd C:\Users\RoyT6\Downloads\Cloudflare\scripts
python sync_data.py --dry-run    # Preview first
python sync_data.py              # Full sync
```

Files synced:
| File | Size | Description |
|------|------|-------------|
| `data/BFD_V23.20.parquet` | 3.6 GB | Full title database |
| `data/BFD_Star_Schema_V23.20.parquet` | 242 MB | Star schema |
| `data/BFD_SAMPLE_10K.parquet` | ~50 MB | Development sample |
| `components/*.json` | ~10 MB | 15 lookup tables |
| `schema/*.json` | ~200 KB | Column definitions |

---

## Step 4: Deploy Cloudflare Worker

```bash
cd C:\Users\RoyT6\Downloads\Cloudflare\worker

# Login to Cloudflare (first time only)
wrangler login

# Deploy the worker
wrangler deploy
```

Output will show your Worker URL:
```
Published viewerdbx-api (1.0.0)
  https://viewerdbx-api.<your-subdomain>.workers.dev
```

**Test the Worker:**
```bash
curl https://viewerdbx-api.<your-subdomain>.workers.dev/
curl https://viewerdbx-api.<your-subdomain>.workers.dev/api/v1/studios
```

---

## Step 5: Configure Replit

### 5.1 Copy Files to Replit

Copy these files from `Cloudflare/replit/` to your Replit project:
- `config.py` → `/config/config.py`
- `data_loader.py` → `/data/loader.py`

### 5.2 Set Environment Variables

In Replit, go to **Tools → Secrets** and add:

| Key | Value |
|-----|-------|
| `CF_WORKER_URL` | `https://viewerdbx-api.<your-subdomain>.workers.dev` |
| `CF_R2_ACCESS_KEY` | `7c5480a741d3aa4534ea916d8247e733` |
| `CF_R2_SECRET_KEY` | `2585afc4012be2c91fe125fa4877c44819d72cf16e090bf0cc3b1eff63692988` |
| `CF_R2_BUCKET` | `viewerdbx-data` |

### 5.3 Update Replit main.py

```python
from fastapi import FastAPI
from data.loader import loader
from config.config import settings

app = FastAPI(title="ViewerDBX API", version="23.20")

@app.get("/")
async def health():
    return {
        "status": "healthy",
        "version": settings.API_VERSION,
        "worker_url": settings.CF_WORKER_URL,
    }

@app.get("/api/v1/studios")
async def get_studios():
    return loader.get_studios()

@app.get("/api/v1/title/{fc_uid}")
async def get_title(fc_uid: str):
    return loader.get_title(fc_uid)
```

---

## Step 6: Sync Full Backup (Optional)

To backup the entire Downloads folder to R2:

```bash
cd C:\Users\RoyT6\Downloads\Cloudflare
python r2_upload.py --dry-run    # Preview
python r2_upload.py              # Full sync to viewerdbx-backup
```

---

## API Endpoints (Worker)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Health check |
| `/api/v1/bfd` | GET | BFD metadata |
| `/api/v1/star` | GET | Star Schema metadata |
| `/api/v1/studios` | GET | Studio list (cached) |
| `/api/v1/countries` | GET | Country weights |
| `/api/v1/platforms` | GET | Platform weights |
| `/api/v1/decay` | GET | Genre decay curves |
| `/api/v1/schema` | GET | Column schema |
| `/api/v1/components/:name` | GET | Any component JSON |
| `/files/:path` | GET | Direct file download |

---

## Performance Expectations

| Operation | Via Worker | Direct R2 |
|-----------|------------|-----------|
| Health check | <50ms | N/A |
| Studios JSON | <100ms (cached) | 200-500ms |
| Sample parquet (10K) | 2-5s | 3-8s |
| Full BFD (3.6GB) | 30-90s | 45-120s |
| Star Schema (242MB) | 10-30s | 15-45s |

**Recommendations:**
- Use Worker for JSON/metadata (edge cached)
- Use Worker for parquet downloads (simpler auth)
- Only use direct R2 for server-side batch processing

---

## Troubleshooting

### Worker returns 404
- Check bucket name in `wrangler.toml` matches R2 bucket
- Verify files were uploaded: `python scripts/sync_data.py --dry-run`

### CORS errors
- Worker handles CORS automatically
- For direct R2, configure CORS in Cloudflare Dashboard

### Replit can't connect
- Verify `CF_WORKER_URL` is set correctly in Secrets
- Test Worker URL directly: `curl <worker_url>/`

### Large file timeouts
- Use column filtering: `loader.load_bfd(columns=['fc_uid', 'title'])`
- Use sample data for development: `loader.load_sample()`

---

## File Structure

```
Cloudflare/
├── worker/
│   ├── worker.js           # Cloudflare Worker code
│   ├── wrangler.toml       # Wrangler configuration
│   └── package.json        # Node dependencies
├── scripts/
│   ├── setup_r2.py         # Create production bucket
│   └── sync_data.py        # Sync data to production
├── replit/
│   ├── .env.example        # Environment template
│   ├── config.py           # Settings loader
│   └── data_loader.py      # Data loading utilities
├── data/                   # Parquet files
├── components/             # JSON lookup tables
├── schema/                 # Column schemas
├── api/                    # Legacy API code
├── docs/                   # Documentation
├── r2_upload.py            # Full backup script
├── README.md               # File manifest
└── DEPLOYMENT.md           # This file
```

---

## Checksums (V23.20)

| File | MD5 |
|------|-----|
| BFD_V23.20.parquet | `b75ab8412192f942c9a8b2c174911269` |
| BFD_Star_Schema_V23.20.parquet | `c01f54937272fc166ff2716ce11e0c09` |

---

**ViewerDBX Platform** | Version 23.20 | GPU-Accelerated Streaming Analytics
