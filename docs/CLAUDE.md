# ViewerDBX Claude Instructions
## VERSION 27.66 | ALGO 95.66 | Cloudflare Deployment Reference

---

**CANONICAL SOURCE:** `C:\Users\RoyT6\Downloads\ALGO Engine\CLAUDE.md`

This is a deployment-focused quick reference. For full documentation, see the ALGO Engine CLAUDE.md.

---

# VIEWERDBX BUS

```python
from viewerdbx_bus import get_bus, initialize_bus_with_components

bus = initialize_bus_with_components()
star_path = bus.resolve_path("star")  # Returns V23.20 path
```

---

# QUICK REFERENCE

| Database | File | Stats |
|----------|------|-------|
| BFD | `BFD_V23.20.parquet` | 765,862 x 1,711 |
| Star | `BFD_Star_Schema_V23.20.parquet` | 182M x 6 (fc_uid, country, platform, period_type, period_year, views) |

**DEPRECATED:** Do NOT use `Cranberry_*` prefixed files - those are V19.x legacy.
**DEPRECATED:** Do NOT use `*_V23.20.parquet` - those lack temporal validation.

---

# STAR SCHEMA STRUCTURE (V23.20)

The Star Schema now has **6 columns** (updated in 95.4):
- `fc_uid` - Title identifier
- `country` - 18 countries (US, GB, CA, etc.)
- `platform` - 48 platforms (Netflix, Prime, etc.)
- `period_type` - q1/q2/q3/q4/h1/h2/annual (NEW)
- `period_year` - Year of period (NEW)
- `views` - Computed view count

**Studio data is NOT in Star Schema** - join with BFD for studio columns.

---

# 3-MODEL GPU ENSEMBLE

| Model | Trees | Device | Weight |
|-------|-------|--------|--------|
| XGBoost | 1350 | GPU (gpu_hist) | ~52% |
| CatBoost | 1350 | GPU (task_type=GPU) | ~35% |
| cuML RF | 1350 | GPU (RAPIDS) | ~13% |

**LightGBM:** DEPRECATED (GPU builds unavailable)

---

# ENGINES

| Engine | Purpose |
|--------|---------|
| FC-ALGO-80 | ML prediction (8 phases) |
| MAPIE | MAPE tracking |
| SCHIG | Daily data collection |
| Abstract | X-feature enrichment |
| Studio | Studio classification |
| Daily Top 10 | Rankings with views |
| Money Engine | ROI, valuation |

---

# CRITICAL RULES

1. **GPU MANDATORY** - cudf, not pandas
2. **1350 trees** - XGBoost, CatBoost, cuML RF
3. **NO views_* in features** - data leakage
4. **Valid metrics:** R² 0.30-0.90, MAPE 5-40%
5. **TEMPORAL VALIDATION** - Run before ML execution
6. **BUS INITIALIZATION** - Use bus for path resolution

---

# BANNED TERMS

| Banned | Use Instead |
|--------|-------------|
| SYNTHETIC | COMPUTED |
| PREDICTED | COMPUTED |
| ESTIMATED | COMPUTED |

---

# R2 DEPLOYMENT FILES

| Priority | Files |
|----------|-------|
| HIGH | `BFD_V23.20.parquet`, `BFD_Star_Schema_V23.20.parquet` |
| MEDIUM | `/Components/*.json` (lookup tables) |
| LOW | `/schema/*.json` (documentation) |

---

**Updated**: 2026-01-18
**ALGO Version**: 95.4
**Bus Version**: 1.0
