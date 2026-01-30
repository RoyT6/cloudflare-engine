#!/usr/bin/env python3
"""
ViewerDBX R2 Setup Script
Creates and configures the production R2 bucket for ViewerDBX

Usage:
    python setup_r2.py              # Create bucket and verify
    python setup_r2.py --status     # Check current status
    python setup_r2.py --cors       # Configure CORS rules
"""

import subprocess
import sys
import argparse
from pathlib import Path

# =============================================================================
# R2 CREDENTIALS (from parent r2_upload.py)
# =============================================================================

R2_ACCESS_KEY = "7c5480a741d3aa4534ea916d8247e733"
R2_SECRET_KEY = "2585afc4012be2c91fe125fa4877c44819d72cf16e090bf0cc3b1eff63692988"
R2_ENDPOINT = "https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com"
R2_ACCOUNT_ID = "410d8a36762e8080b6e63e29382c460b"

# Bucket names
BACKUP_BUCKET = "viewerdbx-backup"
PRODUCTION_BUCKET = "viewerdbx-data"

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def run_wsl_aws(command):
    """Run AWS CLI command via WSL"""
    script = f'''
export AWS_ACCESS_KEY_ID="{R2_ACCESS_KEY}"
export AWS_SECRET_ACCESS_KEY="{R2_SECRET_KEY}"
{command}
'''
    # Write to temp script
    script_path = Path(__file__).parent.parent / ".temp_aws.sh"
    wsl_script_path = f"/mnt/c/Users/RoyT6/Downloads/Cloudflare/.temp_aws.sh"

    try:
        with open(script_path, 'w', newline='\n') as f:
            f.write("#!/bin/bash\n")
            f.write(script)

        cmd = f'wsl -e bash -c "chmod +x \\"{wsl_script_path}\\" && \\"{wsl_script_path}\\""'
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return result.returncode, result.stdout, result.stderr
    finally:
        if script_path.exists():
            script_path.unlink()


def list_buckets():
    """List all R2 buckets"""
    cmd = f'aws s3 ls --endpoint-url {R2_ENDPOINT}'
    code, stdout, stderr = run_wsl_aws(cmd)

    if code == 0:
        print("Existing buckets:")
        for line in stdout.strip().split('\n'):
            if line:
                print(f"  {line}")
        return stdout
    else:
        print(f"Error: {stderr}")
        return None


def create_bucket(bucket_name):
    """Create a new R2 bucket"""
    cmd = f'aws s3 mb s3://{bucket_name} --endpoint-url {R2_ENDPOINT}'
    code, stdout, stderr = run_wsl_aws(cmd)

    if code == 0 or "BucketAlreadyOwnedByYou" in stderr:
        print(f"Bucket '{bucket_name}' ready")
        return True
    else:
        print(f"Error creating bucket: {stderr}")
        return False


def get_bucket_size(bucket_name):
    """Get bucket size statistics"""
    cmd = f'aws s3 ls s3://{bucket_name} --recursive --summarize --endpoint-url {R2_ENDPOINT} | tail -2'
    code, stdout, stderr = run_wsl_aws(cmd)

    if code == 0:
        print(f"\nBucket '{bucket_name}' statistics:")
        for line in stdout.strip().split('\n'):
            if line:
                print(f"  {line.strip()}")
        return True
    return False


def configure_cors(bucket_name):
    """Configure CORS for public access"""
    cors_config = '''{
  "CORSRules": [
    {
      "AllowedOrigins": ["*"],
      "AllowedMethods": ["GET", "HEAD"],
      "AllowedHeaders": ["*"],
      "MaxAgeSeconds": 3600
    }
  ]
}'''

    # Write CORS config to temp file
    cors_path = Path(__file__).parent.parent / ".cors_config.json"
    wsl_cors_path = "/mnt/c/Users/RoyT6/Downloads/Cloudflare/.cors_config.json"

    try:
        with open(cors_path, 'w') as f:
            f.write(cors_config)

        cmd = f'aws s3api put-bucket-cors --bucket {bucket_name} --cors-configuration file://{wsl_cors_path} --endpoint-url {R2_ENDPOINT}'
        code, stdout, stderr = run_wsl_aws(cmd)

        if code == 0:
            print(f"CORS configured for '{bucket_name}'")
            return True
        else:
            print(f"CORS error: {stderr}")
            # R2 may not support CORS via S3 API - use dashboard instead
            print("\nNote: Configure CORS in Cloudflare Dashboard if S3 API fails:")
            print(f"  1. Go to R2 > {bucket_name} > Settings")
            print("  2. Add CORS policy: Allow all origins, GET/HEAD methods")
            return False
    finally:
        if cors_path.exists():
            cors_path.unlink()


# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="ViewerDBX R2 Setup")
    parser.add_argument("--status", action="store_true", help="Show current status")
    parser.add_argument("--cors", action="store_true", help="Configure CORS")
    parser.add_argument("--bucket", default=PRODUCTION_BUCKET, help="Bucket name")
    args = parser.parse_args()

    print("=" * 60)
    print("VIEWERDBX R2 SETUP")
    print("=" * 60)
    print(f"Account ID: {R2_ACCOUNT_ID}")
    print(f"Endpoint:   {R2_ENDPOINT}")
    print()

    if args.status:
        print("[Status Check]")
        list_buckets()
        print()
        get_bucket_size(BACKUP_BUCKET)
        get_bucket_size(PRODUCTION_BUCKET)
        return 0

    if args.cors:
        print(f"[Configuring CORS for {args.bucket}]")
        configure_cors(args.bucket)
        return 0

    # Default: Create production bucket
    print("[1/3] Listing existing buckets...")
    list_buckets()

    print(f"\n[2/3] Creating production bucket '{PRODUCTION_BUCKET}'...")
    if not create_bucket(PRODUCTION_BUCKET):
        return 1

    print(f"\n[3/3] Configuring CORS...")
    configure_cors(PRODUCTION_BUCKET)

    print("\n" + "=" * 60)
    print("SETUP COMPLETE")
    print("=" * 60)
    print(f"\nProduction bucket: {PRODUCTION_BUCKET}")
    print(f"Backup bucket:     {BACKUP_BUCKET}")
    print("\nNext steps:")
    print("  1. Run: python sync_data.py       # Sync data to production")
    print("  2. Run: cd worker && wrangler deploy  # Deploy Worker")
    print("  3. Configure custom domain in Cloudflare Dashboard")

    return 0


if __name__ == "__main__":
    sys.exit(main())
