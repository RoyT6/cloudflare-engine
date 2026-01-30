# ViewerDBX Cloudflare Deployment Guide V2
## Production Deployment Complete

**Version:** 2.0 | **Deployed:** 2026-01-17 | **Status:** LIVE

---

## PRODUCTION URLS

| Service | URL |
|---------|-----|
| **Worker API** | https://viewerdbx-api.roy-410.workers.dev |
| **Health Check** | https://viewerdbx-api.roy-410.workers.dev/ |
| **R2 Bucket** | `viewerdbx-data` (production) |
| **R2 Backup** | `viewerdbx-backup` (full mirror) |

---

## ARCHITECTURE (DEPLOYED)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              USER REQUESTS                                   │
│                    (Ted Sarandos, Media Buyers, Directors, etc.)            │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         REPLIT APPLICATION                                   │
│                    (Data Extraction & Analysis Layer)                        │
│         Set: CF_WORKER_URL=https://viewerdbx-api.roy-410.workers.dev        │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                 CLOUDFLARE WORKER (LIVE)                                     │
│              viewerdbx-api.roy-410.workers.dev                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │ /api/v1/*   │  │ /files/*    │  │ Edge Cache  │  │ CORS        │        │
│  │ REST API    │  │ File Proxy  │  │ (1hr TTL)   │  │ Enabled     │        │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘        │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       CLOUDFLARE R2 STORAGE                                  │
│  ┌─────────────────────────────────┐  ┌─────────────────────────────────┐   │
│  │     viewerdbx-data (PROD)       │  │     viewerdbx-backup (MIRROR)   │   │
│  │  BFD_V23.20.parquet (4.3 GB)    │  │  635 objects / 16.4 GB          │   │
│  │  Star_Schema_V23.20.pq (257 MB) │  │  Full Downloads/ backup         │   │
│  │  15 component JSON files        │  │  Synced 2026-01-17              │   │
│  │  2 schema JSON files            │  │                                 │   │
│  └─────────────────────────────────┘  └─────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## API ENDPOINTS (LIVE)

### Health & Metadata

| Endpoint | Method | Description | Status |
|----------|--------|-------------|--------|
| `/` | GET | Health check + endpoint list | LIVE |
| `/api/v1/bfd` | GET | BFD metadata (rows, columns, size) | LIVE |
| `/api/v1/star` | GET | Star Schema metadata | LIVE |

### Data Endpoints

| Endpoint | Method | Description | Status |
|----------|--------|-------------|--------|
| `/api/v1/countries` | GET | 18 countries + viewership weights | LIVE |
| `/api/v1/platforms` | GET | Platform allocation weights | LIVE |
| `/api/v1/decay` | GET | Genre decay curves (21 genres) | LIVE |
| `/api/v1/schema` | GET | Full V22.00 column schema | LIVE |
| `/api/v1/studios` | GET | 978 studios with classifications | LIVE |
| `/api/v1/components/:name` | GET | Any component JSON by name | LIVE |

### File Downloads

| Endpoint | Method | Description | Status |
|----------|--------|-------------|--------|
| `/files/data/BFD_V23.20.parquet` | GET | Full database (4.3 GB) | LIVE |
| `/files/data/BFD_Star_Schema_V23.20.parquet` | GET | Star schema (257 MB) | LIVE |
| `/files/data/BFD_SAMPLE_10K.parquet` | GET | Dev sample (400 KB) | LIVE |
| `/files/components/:file` | GET | Any component file | LIVE |
| `/files/schema/:file` | GET | Any schema file | LIVE |

---

## QUICK START EXAMPLES

### cURL Commands

```bash
# Health check
curl https://viewerdbx-api.roy-410.workers.dev/

# Get database info
curl https://viewerdbx-api.roy-410.workers.dev/api/v1/bfd

# Get country weights
curl https://viewerdbx-api.roy-410.workers.dev/api/v1/countries

# Get schema
curl https://viewerdbx-api.roy-410.workers.dev/api/v1/schema

# Download sample data
curl -O https://viewerdbx-api.roy-410.workers.dev/files/data/BFD_SAMPLE_10K.parquet
```

### Python Client

```python
import httpx
import polars as pl
import io

WORKER_URL = "https://viewerdbx-api.roy-410.workers.dev"

# Get country weights
countries = httpx.get(f"{WORKER_URL}/api/v1/countries").json()
print(f"US weight: {countries['weights']['US']['weight_percent']}%")

# Load sample data
response = httpx.get(f"{WORKER_URL}/files/data/BFD_SAMPLE_10K.parquet")
df = pl.read_parquet(io.BytesIO(response.content))
print(f"Loaded {len(df)} titles")
```

### JavaScript/Node.js

```javascript
const WORKER_URL = "https://viewerdbx-api.roy-410.workers.dev";

// Health check
const health = await fetch(WORKER_URL).then(r => r.json());
console.log(health.status); // "healthy"

// Get countries
const countries = await fetch(`${WORKER_URL}/api/v1/countries`).then(r => r.json());
console.log(countries.weights.US.weight_percent); // 37
```

---

## REPLIT CONFIGURATION

### Environment Variables (Secrets)

```
CF_WORKER_URL=https://viewerdbx-api.roy-410.workers.dev
CF_R2_BUCKET=viewerdbx-data
API_VERSION=23.20
```

### data_loader.py Usage

```python
from data_loader import loader

# Load sample (fast, for development)
df = loader.load_sample()

# Load specific columns from full BFD
df = loader.load_bfd(columns=['fc_uid', 'title', 'genres', 'views_computed'])

# Get studio data
studios = loader.get_studios()
```

---

## DATABASE SPECIFICATIONS (V23.20)

### BFD (Big Format Database)

| Metric | Value |
|--------|-------|
| File | `BFD_V23.20.parquet` |
| Rows | 765,862 titles |
| Columns | 1,711 attributes |
| Size | 4.3 GB |
| MD5 | `fcc431ab7e3b1902bca351a5cdb444b5` |

### Star Schema

| Metric | Value |
|--------|-------|
| File | `BFD_Star_Schema_V23.20.parquet` |
| Rows | 182,263,620 |
| Columns | 4 (`fc_uid`, `country`, `platform`, `views`) |
| Size | 257 MB |
| MD5 | `8678c30a2d5f7e0e9ddf361521986a3d` |

### Coverage

| Dimension | Count |
|-----------|-------|
| Countries | 18 |
| Platforms | 48 |
| Studios | 978 |
| Genres | 21 |

---

## R2 CREDENTIALS

```
Account ID:     410d8a36762e8080b6e63e29382c460b
Endpoint:       https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com
Access Key:     7c5480a741d3aa4534ea916d8247e733
Buckets:        viewerdbx-data (production)
                viewerdbx-backup (full backup)
```

---

## INTEGRITY VERIFICATION

### Audit Results (2026-01-17)

| Check | Status |
|-------|--------|
| Proof of Work | PASS (`0000fcfe...`, nonce: 9,059) |
| Directory Structure | PASS (9/9 directories) |
| Critical Files | PASS (14/14 files) |
| Data Consistency | PASS (checksums match) |
| Trust Chain | VALID (6 blocks) |

### Audit Files

```
Cloudflare/audit/AUDIT_20260117_203519.json
Cloudflare/audit/TRUST_CHAIN_20260117_203519.json
Cloudflare/audit/SYNC_RESULTS_20260117_203400.json
Cloudflare/logs/sync_log_20260117_203320.json
```

---

## PERFORMANCE

| Operation | Expected Latency |
|-----------|------------------|
| Health check | <50ms |
| JSON endpoints | <100ms (edge cached) |
| Sample parquet (10K) | 2-5s |
| Full BFD (4.3GB) | 30-90s |
| Star Schema (257MB) | 10-30s |

---

## FOLDER STRUCTURE

```
Cloudflare/
├── worker/
│   ├── worker.js           # Cloudflare Worker (deployed)
│   ├── wrangler.toml       # Configuration
│   └── package.json        # Dependencies
├── data/
│   ├── BFD_V23.20.parquet
│   ├── BFD_Star_Schema_V23.20.parquet
│   └── BFD_SAMPLE_10K.parquet
├── components/             # 15 JSON lookup tables
├── schema/                 # V22.00 schema files
├── scripts/
│   ├── setup_r2.py
│   ├── sync_data.py
│   ├── sync_validate.py
│   └── integrity_audit.py
├── replit/
│   ├── config.py
│   ├── data_loader.py
│   └── .env.example
├── api/                    # Legacy API code
├── docs/                   # Documentation
├── audit/                  # Audit logs
├── logs/                   # Execution logs
├── DEPLOYMENT_V2.md        # This file
└── README.md
```

---

## STAKEHOLDER QUERY EXAMPLES

### Ted Sarandos (Chief Content Officer)
```bash
# Top performing genres
curl "https://viewerdbx-api.roy-410.workers.dev/api/v1/decay"

# Country market analysis
curl "https://viewerdbx-api.roy-410.workers.dev/api/v1/countries"
```

### Media Buyer
```bash
# Platform weights for valuation
curl "https://viewerdbx-api.roy-410.workers.dev/api/v1/platforms"

# Studio classifications
curl "https://viewerdbx-api.roy-410.workers.dev/files/components/master_studios_production_companies.json"
```

### Production Planner
```bash
# Full schema for planning
curl "https://viewerdbx-api.roy-410.workers.dev/api/v1/schema"
```

---

## SUPPORT & MAINTENANCE

### Update Worker
```bash
cd C:\Users\RoyT6\Downloads\Cloudflare\worker
npx wrangler deploy
```

### Sync Data to Production
```bash
cd C:\Users\RoyT6\Downloads\Cloudflare\scripts
python sync_data.py
```

### Full Backup
```bash
cd C:\Users\RoyT6\Downloads\Cloudflare
python r2_upload.py
```

### Run Integrity Audit
```bash
cd C:\Users\RoyT6\Downloads\Cloudflare\scripts
python integrity_audit.py
```

---

**ViewerDBX Platform** | Version 23.20 | Production Deployment
**Worker:** viewerdbx-api.roy-410.workers.dev
**Deployed:** 2026-01-17 20:45 UTC
