# ViewerDBX Cloudflare Deployment Package
## Complete File Manifest for R2 Upload

**Version:** 22.02 | **Created:** 2026-01-17

---

## FOLDER STRUCTURE

```
Cloudflare/
├── README.md                 # This file
├── data/                     # Core data files (Parquet)
├── components/               # Lookup tables (JSON)
├── api/                      # API server code (Python)
├── docs/                     # Documentation (Markdown)
└── schema/                   # Data schemas (JSON)
```

---

## FILE MANIFEST

### /data (Core Data Files)

| File | Size | Description |
|------|------|-------------|
| `BFD_V23.20.parquet` | 3.6 GB | Full title database (765,862 titles, 1,711 columns) |
| `BFD_Star_Schema_V23.20.parquet` | 242 MB | Normalized views (182M rows: fc_uid, country, platform, views) |
| `BFD_SAMPLE_10K.parquet` | 381 KB | Development sample (10K titles) |

**R2 Upload Priority:** HIGH - These are the primary data assets

---

### /components (Lookup Tables)

| File | Size | Purpose |
|------|------|---------|
| `country_viewership_weights_2025.json` | 8 KB | Country allocation percentages (18 countries) |
| `platform_allocation_weights.json` | 31 KB | Platform splits by country/genre |
| `platform_canonical_mapping.json` | 9 KB | Platform name normalization |
| `cranberry genre decay table.json` | 4 KB | Genre decay curves (21 genres) |
| `genre_performance_2025.json` | 3 KB | Genre performance metrics |
| `master_studios_production_companies.json` | 37 KB | Studio master list (978 studios) |
| `streaming_lookup_global.json` | 1.7 MB | Global streaming availability |
| `streaming_lookup_us.json` | 289 KB | US platform availability |
| `streaming_lookup_gb.json` | 250 KB | UK platform availability |
| `streaming_financial_data_Q4_2025.json` | 16 KB | Platform financials (ARPU, subscribers) |
| `worlds_streaming_platforms_by_country.json` | 30 KB | Platform coverage by country |
| `FC_COLUMN_SCHEMA_2026_v3_2.json` | 17 KB | BFD column definitions |
| `api_countries.json` | 4.3 MB | Country metadata for API |
| `TRAINING_DATA_STATS.json` | 1 KB | ML training statistics |
| `VERSION_REGISTRY.json` | 3 KB | Version tracking |

**R2 Upload Priority:** MEDIUM - Required for API functionality

---

### /api (API Server Code)

| File | Size | Purpose |
|------|------|---------|
| `api_server.py` | 13 KB | FastAPI server with REST endpoints |
| `vdb_money_engine.py` | 46 KB | Core economics & valuation engine |
| `money_engine_interop.py` | 24 KB | Data integration utilities |

**Deployment:** Copy to Replit `/api/` directory

---

### /docs (Documentation)

| File | Size | Purpose |
|------|------|---------|
| `REPLIT_INSTRUCTIONS.md` | 21 KB | **PRIMARY** - Replit integration guide |
| `CLAUDE.md` | 1 KB | Quick reference for AI assistants |
| `FC-ALGO-80.md` | 100 KB | ML algorithm specification |
| `VDB_MONEY_ENGINE_SPECIFICATION.md` | 27 KB | Money Engine API docs |
| `VDB_MONEY_ENGINE_REPLIT_ML_INSTRUCTIONS.md` | 51 KB | ML integration guide |
| `The 9 Sets and 56 Signals of Abstract Data.md` | 9 KB | Feature engineering reference |

**Deployment:** Reference documentation, not uploaded to R2

---

### /schema (Data Schemas)

| File | Size | Purpose |
|------|------|---------|
| `SCHEMA_V22.00.json` | 87 KB | Column definitions for V22 |
| `SCHEMA_CURRENT.json` | 85 KB | Current active schema |

**R2 Upload Priority:** LOW - Useful for API consumers

---

## CLOUDFLARE R2 UPLOAD GUIDE

### 1. Create R2 Bucket

```bash
# Using Wrangler CLI
wrangler r2 bucket create viewerdbx-data
```

### 2. Upload Data Files

```bash
# Large data files (use multipart upload)
wrangler r2 object put viewerdbx-data/data/BFD_V23.20.parquet --file data/BFD_V23.20.parquet
wrangler r2 object put viewerdbx-data/data/BFD_Star_Schema_V23.20.parquet --file data/BFD_Star_Schema_V23.20.parquet
wrangler r2 object put viewerdbx-data/data/BFD_SAMPLE_10K.parquet --file data/BFD_SAMPLE_10K.parquet

# Component files
for file in components/*.json; do
  wrangler r2 object put "viewerdbx-data/$file" --file "$file"
done

# Schema files
for file in schema/*.json; do
  wrangler r2 object put "viewerdbx-data/$file" --file "$file"
done
```

### 3. Configure Public Access (Optional)

Create a Cloudflare Worker or R2 public bucket for read access:

```javascript
// worker.js - Simple R2 proxy
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const key = url.pathname.slice(1);

    const object = await env.BUCKET.get(key);
    if (!object) {
      return new Response('Not found', { status: 404 });
    }

    return new Response(object.body, {
      headers: {
        'Content-Type': object.httpMetadata?.contentType || 'application/octet-stream',
        'Cache-Control': 'public, max-age=3600',
      },
    });
  },
};
```

### 4. Environment Variables for Replit

Set these in Replit Secrets:

```
CF_R2_ENDPOINT=https://<account_id>.r2.cloudflarestorage.com
CF_R2_ACCESS_KEY=<your_access_key>
CF_R2_SECRET_KEY=<your_secret_key>
CF_R2_BUCKET=viewerdbx-data
CF_CDN_URL=https://data.viewerdbx.com  # Your custom domain or worker URL
```

---

## DATA VERSIONING

| Version | Date | Changes |
|---------|------|---------|
| V23.20 | 2026-01-17 | Current release |
| V22.01 | 2026-01-16 | Previous release |
| V19.82 | 2026-01-10 | Stable baseline |

**Version Update Process:**
1. Update `VERSION_REGISTRY.json` with new version
2. Upload new parquet files with version suffix
3. Update `SCHEMA_CURRENT.json` symlink
4. Notify Replit app to refresh cache

---

## API ENDPOINTS (from api_server.py)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `GET /` | Health check | Returns platform status |
| `GET /api/v1/platforms` | List | All supported platforms |
| `GET /api/v1/countries` | List | All supported countries |
| `POST /api/v1/valuation/full` | Compute | Full title valuation |
| `POST /api/v1/revenue/ads` | Compute | Ad revenue calculation |
| `GET /api/v1/decay/{genre}` | Lookup | Genre decay multiplier |
| `POST /api/v1/platform/compare` | Compute | Multi-platform comparison |

---

## REPLIT QUICK START

1. **Clone this structure** to your Replit project
2. **Copy `/api/`** files to Replit `/api/` directory
3. **Set environment variables** in Replit Secrets
4. **Run:** `uvicorn api.api_server:app --host 0.0.0.0 --port 8080`

See `docs/REPLIT_INSTRUCTIONS.md` for complete setup guide.

---

## FILE SIZE SUMMARY

| Category | Count | Total Size |
|----------|-------|------------|
| Data (parquet) | 3 | 3.74 GB |
| Components (JSON) | 15 | 6.9 MB |
| API (Python) | 3 | 85 KB |
| Docs (Markdown) | 6 | 210 KB |
| Schema (JSON) | 2 | 173 KB |
| **TOTAL** | **29** | **~3.75 GB** |

---

## SUPPORT

- **Platform:** ViewerDBX V23.20
- **Documentation:** See `/docs/REPLIT_INSTRUCTIONS.md`
- **Schema Reference:** See `/schema/SCHEMA_V22.00.json`

---

**ViewerDBX Platform** | GPU-Accelerated Streaming Analytics
