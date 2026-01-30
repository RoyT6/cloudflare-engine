/**
 * ViewerDBX Cloudflare Worker
 * Serves data from R2 with caching, CORS, and API routing
 *
 * Endpoints:
 *   GET /                     - Health check
 *   GET /api/v1/data/:key     - Fetch any file from R2
 *   GET /api/v1/bfd           - Get BFD metadata (not full file)
 *   GET /api/v1/star          - Get Star Schema metadata
 *   GET /api/v1/studios       - Get studio list (cached)
 *   GET /api/v1/components/:name - Get component JSON
 *   GET /api/v1/schema        - Get current schema
 *   GET /files/:path          - Direct file access (for Replit)
 */

const CORS_HEADERS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, HEAD, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, Authorization',
  'Access-Control-Max-Age': '86400',
};

const CACHE_CONTROL = {
  parquet: 'public, max-age=3600',      // 1 hour for data files
  json: 'public, max-age=300',          // 5 minutes for JSON
  schema: 'public, max-age=86400',      // 24 hours for schema
};

// File paths in R2 bucket
const R2_PATHS = {
  bfd: 'data/BFD_V23.20.parquet',
  star: 'data/BFD_Star_Schema_V23.20.parquet',
  sample: 'data/BFD_SAMPLE_10K.parquet',
  starSample: 'Star_SAMPLE.parquet',
  studios: 'components/master_studios_production_companies.json',
  schema: 'schema/SCHEMA_V22.00.json',
  countries: 'components/country_viewership_weights_2025.json',
  platforms: 'components/platform_allocation_weights.json',
  decay: 'components/cranberry genre decay table.json',
};

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const path = url.pathname;

    // Handle CORS preflight
    if (request.method === 'OPTIONS') {
      return new Response(null, { headers: CORS_HEADERS });
    }

    try {
      // Route handling
      if (path === '/' || path === '/health') {
        return jsonResponse({
          status: 'healthy',
          platform: 'ViewerDBX',
          version: env.API_VERSION || '23.20',
          environment: env.ENVIRONMENT || 'production',
          endpoints: {
            health: '/',
            bfd: '/api/v1/bfd',
            star: '/api/v1/star',
            studios: '/api/v1/studios',
            components: '/api/v1/components/:name',
            schema: '/api/v1/schema',
            files: '/files/:path',
          },
          database: {
            bfd: 'BFD_V23.20.parquet (765,862 x 1,711)',
            star: 'BFD_Star_Schema_V23.20.parquet (182M x 4)',
          }
        });
      }

      // API Routes
      if (path.startsWith('/api/v1/')) {
        return handleApiRoute(path, url, env, ctx);
      }

      // Direct file access for Replit
      if (path.startsWith('/files/')) {
        const filePath = path.replace('/files/', '');
        return serveR2File(env.R2_BUCKET, filePath, ctx);
      }

      // Legacy data routes (for compatibility)
      if (path.startsWith('/data/') || path.startsWith('/components/') || path.startsWith('/schema/')) {
        const filePath = path.slice(1); // Remove leading slash
        return serveR2File(env.R2_BUCKET, filePath, ctx);
      }

      return jsonResponse({ error: 'Not found', path }, 404);

    } catch (err) {
      console.error('Worker error:', err);
      return jsonResponse({ error: err.message, stack: err.stack }, 500);
    }
  }
};

async function handleApiRoute(path, url, env, ctx) {
  const route = path.replace('/api/v1/', '');

  // BFD metadata
  if (route === 'bfd') {
    return jsonResponse({
      file: 'BFD_V23.20.parquet',
      rows: 765862,
      columns: 1711,
      size_gb: 4.2,
      download_url: '/files/data/BFD_V23.20.parquet',
      sample_url: '/files/data/BFD_SAMPLE_10K.parquet',
      description: 'Full title database with ML features and computed views',
    }, 200, CACHE_CONTROL.json);
  }

  // Star Schema metadata
  if (route === 'star') {
    return jsonResponse({
      file: 'BFD_Star_Schema_V23.20.parquet',
      rows: 182263620,
      columns: 4,
      column_names: ['fc_uid', 'country', 'platform', 'views'],
      size_mb: 242,
      download_url: '/files/data/BFD_Star_Schema_V23.20.parquet',
      description: 'Normalized view distribution (no studio columns - join with BFD)',
    }, 200, CACHE_CONTROL.json);
  }

  // Studios list (cached at edge)
  if (route === 'studios') {
    const cacheKey = new Request(url.toString(), request);
    const cache = caches.default;

    let response = await cache.match(cacheKey);
    if (response) {
      return response;
    }

    const object = await env.R2_BUCKET.get(R2_PATHS.studios);
    if (!object) {
      return jsonResponse({ error: 'Studios file not found' }, 404);
    }

    const data = await object.json();
    response = jsonResponse(data, 200, CACHE_CONTROL.json);

    ctx.waitUntil(cache.put(cacheKey, response.clone()));
    return response;
  }

  // Schema
  if (route === 'schema') {
    const object = await env.R2_BUCKET.get(R2_PATHS.schema);
    if (!object) {
      return jsonResponse({ error: 'Schema not found' }, 404);
    }
    const data = await object.json();
    return jsonResponse(data, 200, CACHE_CONTROL.schema);
  }

  // Countries
  if (route === 'countries') {
    const object = await env.R2_BUCKET.get(R2_PATHS.countries);
    if (!object) {
      return jsonResponse({ error: 'Countries file not found' }, 404);
    }
    const data = await object.json();
    return jsonResponse(data, 200, CACHE_CONTROL.json);
  }

  // Platforms
  if (route === 'platforms') {
    const object = await env.R2_BUCKET.get(R2_PATHS.platforms);
    if (!object) {
      return jsonResponse({ error: 'Platforms file not found' }, 404);
    }
    const data = await object.json();
    return jsonResponse(data, 200, CACHE_CONTROL.json);
  }

  // Decay curves
  if (route === 'decay') {
    const object = await env.R2_BUCKET.get(R2_PATHS.decay);
    if (!object) {
      return jsonResponse({ error: 'Decay file not found' }, 404);
    }
    const data = await object.json();
    return jsonResponse(data, 200, CACHE_CONTROL.json);
  }

  // Component files
  if (route.startsWith('components/')) {
    const componentName = route.replace('components/', '');
    const filePath = `components/${componentName}.json`;
    const object = await env.R2_BUCKET.get(filePath);
    if (!object) {
      return jsonResponse({ error: `Component '${componentName}' not found` }, 404);
    }
    const data = await object.json();
    return jsonResponse(data, 200, CACHE_CONTROL.json);
  }

  // Generic data fetch
  if (route.startsWith('data/')) {
    const key = route.replace('data/', '');
    return serveR2File(env.R2_BUCKET, `data/${key}`, ctx);
  }

  return jsonResponse({ error: 'Unknown API route', route }, 404);
}

async function serveR2File(bucket, key, ctx) {
  const object = await bucket.get(key);

  if (!object) {
    return jsonResponse({ error: 'File not found', key }, 404);
  }

  const headers = new Headers(CORS_HEADERS);

  // Set content type based on extension
  if (key.endsWith('.parquet')) {
    headers.set('Content-Type', 'application/octet-stream');
    headers.set('Content-Disposition', `attachment; filename="${key.split('/').pop()}"`);
    headers.set('Cache-Control', CACHE_CONTROL.parquet);
  } else if (key.endsWith('.json')) {
    headers.set('Content-Type', 'application/json');
    headers.set('Cache-Control', CACHE_CONTROL.json);
  } else {
    headers.set('Content-Type', object.httpMetadata?.contentType || 'application/octet-stream');
  }

  // Add ETag for caching
  if (object.httpEtag) {
    headers.set('ETag', object.httpEtag);
  }

  return new Response(object.body, { headers });
}

function jsonResponse(data, status = 200, cacheControl = null) {
  const headers = new Headers(CORS_HEADERS);
  headers.set('Content-Type', 'application/json');
  if (cacheControl) {
    headers.set('Cache-Control', cacheControl);
  }
  return new Response(JSON.stringify(data, null, 2), { status, headers });
}
