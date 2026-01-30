#!/usr/bin/env python3
"""
ViewerDBX Data Sync Script
Syncs ViewerDBX data files to production R2 bucket

This script syncs ONLY the necessary files for the Replit API:
- data/*.parquet (BFD, Star Schema, samples)
- components/*.json (lookup tables)
- schema/*.json (column definitions)

Usage:
    python sync_data.py                 # Full sync
    python sync_data.py --dry-run       # Preview only
    python sync_data.py --data-only     # Only parquet files
    python sync_data.py --components    # Only JSON components
"""

import subprocess
import sys
import argparse
from pathlib import Path
from datetime import datetime

# =============================================================================
# R2 CREDENTIALS
# =============================================================================

R2_ACCESS_KEY = "7c5480a741d3aa4534ea916d8247e733"
R2_SECRET_KEY = "2585afc4012be2c91fe125fa4877c44819d72cf16e090bf0cc3b1eff63692988"
R2_ENDPOINT = "https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com"

PRODUCTION_BUCKET = "viewerdbx-data"
CLOUDFLARE_DIR = Path(__file__).parent.parent

# =============================================================================
# FILE MAPPINGS
# =============================================================================

# Files to sync to production bucket
DATA_FILES = {
    # Core data files
    "data/BFD_V23.20.parquet": "data/BFD_V23.20.parquet",
    "data/BFD_Star_Schema_V23.20.parquet": "data/BFD_Star_Schema_V23.20.parquet",
    "data/BFD_SAMPLE_10K.parquet": "data/BFD_SAMPLE_10K.parquet",
    # Root-level samples (for compatibility)
    "BFD_SAMPLE_10K.parquet": "BFD_SAMPLE_10K.parquet",
    "Star_SAMPLE.parquet": "Star_SAMPLE.parquet",
}

COMPONENT_FILES = [
    "components/master_studios_production_companies.json",
    "components/country_viewership_weights_2025.json",
    "components/platform_allocation_weights.json",
    "components/platform_canonical_mapping.json",
    "components/cranberry genre decay table.json",
    "components/genre_performance_2025.json",
    "components/streaming_financial_data_Q4_2025.json",
    "components/streaming_lookup_global.json",
    "components/streaming_lookup_us.json",
    "components/streaming_lookup_gb.json",
    "components/worlds_streaming_platforms_by_country.json",
    "components/api_countries.json",
    "components/FC_COLUMN_SCHEMA_2026_v3_2.json",
    "components/TRAINING_DATA_STATS.json",
    "components/VERSION_REGISTRY.json",
]

SCHEMA_FILES = [
    "schema/SCHEMA_V22.00.json",
    "schema/SCHEMA_CURRENT.json",
]

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def windows_to_wsl_path(win_path):
    """Convert Windows path to WSL path"""
    path = str(win_path).replace("\\", "/")
    if len(path) >= 2 and path[1] == ":":
        drive = path[0].lower()
        path = f"/mnt/{drive}{path[2:]}"
    return path


def run_wsl_aws(command, stream=False):
    """Run AWS CLI command via WSL"""
    script = f'''
export AWS_ACCESS_KEY_ID="{R2_ACCESS_KEY}"
export AWS_SECRET_ACCESS_KEY="{R2_SECRET_KEY}"
{command}
'''
    script_path = CLOUDFLARE_DIR / ".temp_sync.sh"
    wsl_script_path = windows_to_wsl_path(script_path)

    try:
        with open(script_path, 'w', newline='\n') as f:
            f.write("#!/bin/bash\n")
            f.write(script)

        cmd = f'wsl -e bash -c "chmod +x \\"{wsl_script_path}\\" && \\"{wsl_script_path}\\""'

        if stream:
            process = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, text=True, bufsize=1)
            output = []
            for line in process.stdout:
                print(line, end='', flush=True)
                output.append(line)
            process.wait()
            return process.returncode, ''.join(output), ''
        else:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            return result.returncode, result.stdout, result.stderr
    finally:
        if script_path.exists():
            script_path.unlink()


def upload_file(local_path, s3_key, dry_run=False):
    """Upload a single file to R2"""
    full_path = CLOUDFLARE_DIR / local_path

    if not full_path.exists():
        print(f"  SKIP (not found): {local_path}")
        return False

    wsl_path = windows_to_wsl_path(full_path)
    size_mb = full_path.stat().st_size / (1024 * 1024)

    if dry_run:
        print(f"  [DRY RUN] Would upload: {local_path} ({size_mb:.1f} MB) -> s3://{PRODUCTION_BUCKET}/{s3_key}")
        return True

    print(f"  Uploading: {local_path} ({size_mb:.1f} MB)...")
    cmd = f'aws s3 cp "{wsl_path}" "s3://{PRODUCTION_BUCKET}/{s3_key}" --endpoint-url {R2_ENDPOINT}'
    code, stdout, stderr = run_wsl_aws(cmd)

    if code == 0:
        print(f"    OK: {s3_key}")
        return True
    else:
        print(f"    ERROR: {stderr}")
        return False


def sync_directory(local_dir, s3_prefix, dry_run=False):
    """Sync a directory to R2"""
    full_path = CLOUDFLARE_DIR / local_dir

    if not full_path.exists():
        print(f"  SKIP (directory not found): {local_dir}")
        return False

    wsl_path = windows_to_wsl_path(full_path)

    dryrun_flag = "--dryrun" if dry_run else ""

    print(f"  Syncing: {local_dir}/ -> s3://{PRODUCTION_BUCKET}/{s3_prefix}/")
    cmd = f'aws s3 sync "{wsl_path}" "s3://{PRODUCTION_BUCKET}/{s3_prefix}" --endpoint-url {R2_ENDPOINT} {dryrun_flag}'
    code, stdout, stderr = run_wsl_aws(cmd, stream=True)

    return code == 0


# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Sync ViewerDBX data to R2")
    parser.add_argument("--dry-run", action="store_true", help="Preview without uploading")
    parser.add_argument("--data-only", action="store_true", help="Only sync parquet files")
    parser.add_argument("--components", action="store_true", help="Only sync component JSON files")
    parser.add_argument("--schema", action="store_true", help="Only sync schema files")
    args = parser.parse_args()

    print("=" * 60)
    print("VIEWERDBX DATA SYNC TO R2")
    print("=" * 60)
    print(f"Source:      {CLOUDFLARE_DIR}")
    print(f"Destination: s3://{PRODUCTION_BUCKET}")
    print(f"Mode:        {'DRY RUN' if args.dry_run else 'LIVE'}")
    print()

    success = True

    # Determine what to sync
    sync_all = not (args.data_only or args.components or args.schema)

    # Sync data files
    if sync_all or args.data_only:
        print("[1] Syncing data files...")
        for local, s3_key in DATA_FILES.items():
            if not upload_file(local, s3_key, args.dry_run):
                success = False
        print()

    # Sync components
    if sync_all or args.components:
        print("[2] Syncing component files...")
        for file in COMPONENT_FILES:
            if not upload_file(file, file, args.dry_run):
                # Non-critical, continue
                pass
        print()

    # Sync schema
    if sync_all or args.schema:
        print("[3] Syncing schema files...")
        for file in SCHEMA_FILES:
            if not upload_file(file, file, args.dry_run):
                pass
        print()

    print("=" * 60)
    if args.dry_run:
        print("DRY RUN COMPLETE - No files were uploaded")
    elif success:
        print("SYNC COMPLETE")
        print(f"Timestamp: {datetime.now().isoformat()}")
        print()
        print("Worker URL (after deployment):")
        print("  https://viewerdbx-api.<your-subdomain>.workers.dev")
        print()
        print("Direct file URLs:")
        print(f"  BFD:  /files/data/BFD_V23.20.parquet")
        print(f"  Star: /files/data/BFD_Star_Schema_V23.20.parquet")
    else:
        print("SYNC COMPLETED WITH ERRORS")
    print("=" * 60)

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
