#!/usr/bin/env python3
"""
Cloudflare R2 Upload Script - AWS CLI Version (via WSL)
Uploads entire Downloads directory to Cloudflare R2 storage using aws s3 sync

Requirements:
    - WSL with AWS CLI installed (aws-cli/2.33.1+)
    - Python 3.12+ in WSL

Usage:
    python r2_upload.py                    # Full sync
    python r2_upload.py --dry-run          # Preview only
    python r2_upload.py --bucket NAME      # Custom bucket
    python r2_upload.py --delete           # Sync with delete (mirror)
"""

import subprocess
import sys
import os
import argparse
import tempfile
from pathlib import Path
from datetime import datetime

# =============================================================================
# R2 CREDENTIALS
# =============================================================================

R2_ACCESS_KEY = "7c5480a741d3aa4534ea916d8247e733"
R2_SECRET_KEY = "2585afc4012be2c91fe125fa4877c44819d72cf16e090bf0cc3b1eff63692988"
R2_ENDPOINT = "https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com"

# =============================================================================
# DEFAULT CONFIGURATION
# =============================================================================

DEFAULT_SOURCE = r"C:\Users\RoyT6\Downloads"
DEFAULT_BUCKET = "viewerdbx-backup"

# Exclude patterns for aws s3 sync
EXCLUDE_PATTERNS = [
    ".git/*",
    "__pycache__/*",
    ".claude/*",
    "node_modules/*",
    "*.pyc",
    "*.tmp",
    "~$*",
    "Thumbs.db",
    ".DS_Store",
    ".r2_temp_script.sh",
    "nul",
    "*/nul",
    "r2_upload.py",
]

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def windows_to_wsl_path(win_path):
    """Convert Windows path to WSL path"""
    path = win_path.replace("\\", "/")
    if len(path) >= 2 and path[1] == ":":
        drive = path[0].lower()
        path = f"/mnt/{drive}{path[2:]}"
    return path


def run_wsl_script(script_content, capture=True):
    """Write script to temp file and execute via WSL"""
    # Write script to temp file in Downloads (accessible to WSL)
    script_path = Path(DEFAULT_SOURCE) / ".r2_temp_script.sh"
    wsl_script_path = windows_to_wsl_path(str(script_path))

    try:
        with open(script_path, 'w', newline='\n') as f:
            f.write("#!/bin/bash\n")
            f.write(script_content)

        # Make executable and run
        cmd = f'wsl -e bash -c "chmod +x \\"{wsl_script_path}\\" && \\"{wsl_script_path}\\""'

        if capture:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            return result.returncode, result.stdout, result.stderr
        else:
            process = subprocess.Popen(
                cmd,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            output_lines = []
            for line in process.stdout:
                print(line, end='', flush=True)
                output_lines.append(line)
            process.wait()
            return process.returncode, ''.join(output_lines), ''
    finally:
        # Cleanup
        if script_path.exists():
            script_path.unlink()


def check_aws_cli():
    """Verify AWS CLI is available in WSL"""
    script = "aws --version"
    code, stdout, stderr = run_wsl_script(script)
    if code == 0:
        print(f"  AWS CLI: {stdout.strip()}")
        return True
    else:
        print(f"  ERROR: AWS CLI not found in WSL")
        print(f"  {stderr}")
        return False


def configure_r2_profile():
    """Test R2 connection"""
    script = f'''
export AWS_ACCESS_KEY_ID="{R2_ACCESS_KEY}"
export AWS_SECRET_ACCESS_KEY="{R2_SECRET_KEY}"
aws s3 ls --endpoint-url {R2_ENDPOINT}
'''
    code, stdout, stderr = run_wsl_script(script)

    if code == 0:
        print("  R2 connection: OK")
        if stdout.strip():
            print("  Existing buckets:")
            for line in stdout.strip().split('\n'):
                print(f"    {line}")
        return True
    else:
        print(f"  R2 connection: FAILED")
        print(f"  {stderr}")
        return False


def ensure_bucket(bucket_name):
    """Create bucket if it doesn't exist"""
    script = f'''
export AWS_ACCESS_KEY_ID="{R2_ACCESS_KEY}"
export AWS_SECRET_ACCESS_KEY="{R2_SECRET_KEY}"
if aws s3 ls "s3://{bucket_name}" --endpoint-url {R2_ENDPOINT} 2>&1 | grep -q "NoSuchBucket"; then
    echo "Creating bucket..."
    aws s3 mb "s3://{bucket_name}" --endpoint-url {R2_ENDPOINT}
else
    echo "Bucket exists"
fi
'''
    code, stdout, stderr = run_wsl_script(script)

    if "Creating bucket" in stdout:
        print(f"  Created bucket: {bucket_name}")
    else:
        print(f"  Bucket exists: {bucket_name}")

    return code == 0 or "Bucket exists" in stdout


def sync_to_r2(source_dir, bucket_name, dry_run=False, delete=False, exclude_patterns=None):
    """Sync directory to R2 using aws s3 sync"""
    wsl_source = windows_to_wsl_path(source_dir)

    # Build exclude options
    excludes = ""
    if exclude_patterns:
        for pattern in exclude_patterns:
            excludes += f' --exclude "{pattern}"'

    # Build command options
    options = ""
    if dry_run:
        options += " --dryrun"
    if delete:
        options += " --delete"

    script = f'''
export AWS_ACCESS_KEY_ID="{R2_ACCESS_KEY}"
export AWS_SECRET_ACCESS_KEY="{R2_SECRET_KEY}"
aws s3 sync "{wsl_source}" "s3://{bucket_name}" --endpoint-url {R2_ENDPOINT}{options}{excludes}
'''

    print(f"\n  Syncing: {wsl_source} -> s3://{bucket_name}")
    print("-" * 60)

    code, stdout, stderr = run_wsl_script(script, capture=False)
    return code == 0


def get_bucket_stats(bucket_name):
    """Get bucket statistics"""
    script = f'''
export AWS_ACCESS_KEY_ID="{R2_ACCESS_KEY}"
export AWS_SECRET_ACCESS_KEY="{R2_SECRET_KEY}"
aws s3 ls "s3://{bucket_name}" --recursive --endpoint-url {R2_ENDPOINT} --summarize | tail -2
'''
    code, stdout, stderr = run_wsl_script(script)

    if code == 0 and stdout.strip():
        print("\n  Bucket Statistics:")
        for line in stdout.strip().split('\n'):
            print(f"    {line.strip()}")


# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Upload to Cloudflare R2 via AWS CLI (WSL)")
    parser.add_argument("--source", default=DEFAULT_SOURCE, help="Source directory")
    parser.add_argument("--bucket", default=DEFAULT_BUCKET, help="R2 bucket name")
    parser.add_argument("--dry-run", action="store_true", help="Preview without uploading")
    parser.add_argument("--delete", action="store_true", help="Delete files not in source (mirror)")
    parser.add_argument("--no-exclude", action="store_true", help="Don't apply exclude patterns")
    args = parser.parse_args()

    print("=" * 60)
    print("CLOUDFLARE R2 SYNC - AWS CLI via WSL")
    print("=" * 60)
    print(f"  Source:   {args.source}")
    print(f"  Bucket:   {args.bucket}")
    print(f"  Endpoint: {R2_ENDPOINT}")
    print(f"  Mode:     {'DRY RUN' if args.dry_run else 'LIVE'}")
    if args.delete:
        print(f"  Delete:   ENABLED (mirror mode)")
    print()

    # Check prerequisites
    print("[1/4] Checking AWS CLI...")
    if not check_aws_cli():
        return 1

    print("\n[2/4] Testing R2 connection...")
    if not configure_r2_profile():
        return 1

    print(f"\n[3/4] Ensuring bucket exists...")
    if not ensure_bucket(args.bucket):
        return 1

    print(f"\n[4/4] Syncing to R2...")
    exclude = EXCLUDE_PATTERNS if not args.no_exclude else None
    success = sync_to_r2(
        args.source,
        args.bucket,
        dry_run=args.dry_run,
        delete=args.delete,
        exclude_patterns=exclude
    )

    if success:
        print("\n" + "=" * 60)
        print("SYNC COMPLETE")
        print("=" * 60)
        get_bucket_stats(args.bucket)
        print(f"\n  Timestamp: {datetime.now().isoformat()}")
        print("\nDone!")
        return 0
    else:
        print("\n" + "=" * 60)
        print("SYNC FAILED")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
