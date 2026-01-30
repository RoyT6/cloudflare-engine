#!/bin/bash
# R2 V26 Batch Upload Script
# Uploads specified folders and files to Cloudflare R2

export AWS_ACCESS_KEY_ID="7c5480a741d3aa4534ea916d8247e733"
export AWS_SECRET_ACCESS_KEY="2585afc4012be2c91fe125fa4877c44819d72cf16e090bf0cc3b1eff63692988"
ENDPOINT="https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com"
BUCKET="viewerdbx-backup"
BASE="/mnt/c/Users/RoyT6/Downloads"

echo "=============================================="
echo "R2 V26 BATCH UPLOAD - Starting"
echo "=============================================="
echo ""

# List of folders to upload
FOLDERS=(
    "FreshIn"
    "GPU Enablement"
    "HTML"
    "MAPIE"
    "Merge Engine"
    "Orchestrator"
    "Parallel Engine"
    "Schema"
    "ToMerge"
    "VBUS"
    "Views TRaining Data"
    "Weighters"
    "ALGO Engine 2"
    "AUDIT_LOGS"
    "Components"
    "Credibility"
    "Freckles"
)

# Upload folders
for folder in "${FOLDERS[@]}"; do
    echo "----------------------------------------------"
    echo "Uploading folder: $folder"
    echo "----------------------------------------------"
    if [ -d "$BASE/$folder" ]; then
        aws s3 sync "$BASE/$folder" "s3://$BUCKET/$folder" \
            --endpoint-url "$ENDPOINT" \
            --exclude ".git/*" \
            --exclude "__pycache__/*" \
            --exclude ".claude/*" \
            --exclude "node_modules/*" \
            --exclude "*.pyc" \
            --exclude "*.tmp" \
            --exclude "~\$*" \
            --exclude "Thumbs.db" \
            --exclude ".DS_Store"
        if [ $? -eq 0 ]; then
            echo "  SUCCESS: $folder"
        else
            echo "  FAILED: $folder"
        fi
    else
        echo "  SKIPPED: $folder (directory not found)"
    fi
    echo ""
done

# Upload individual files
echo "----------------------------------------------"
echo "Uploading individual files"
echo "----------------------------------------------"

if [ -f "$BASE/BFD_V26.00.parquet" ]; then
    echo "Uploading BFD_V26.00.parquet (this may take a while)..."
    aws s3 cp "$BASE/BFD_V26.00.parquet" "s3://$BUCKET/BFD_V26.00.parquet" --endpoint-url "$ENDPOINT"
    if [ $? -eq 0 ]; then
        echo "  SUCCESS: BFD_V26.00.parquet"
    else
        echo "  FAILED: BFD_V26.00.parquet"
    fi
else
    echo "  SKIPPED: BFD_V26.00.parquet (file not found)"
fi

if [ -f "$BASE/BFD_V26.00_perf.txt" ]; then
    aws s3 cp "$BASE/BFD_V26.00_perf.txt" "s3://$BUCKET/BFD_V26.00_perf.txt" --endpoint-url "$ENDPOINT"
    if [ $? -eq 0 ]; then
        echo "  SUCCESS: BFD_V26.00_perf.txt"
    else
        echo "  FAILED: BFD_V26.00_perf.txt"
    fi
else
    echo "  SKIPPED: BFD_V26.00_perf.txt (file not found)"
fi

echo ""
echo "=============================================="
echo "R2 V26 BATCH UPLOAD - Complete"
echo "=============================================="

# Show bucket summary
echo ""
echo "Bucket summary:"
aws s3 ls "s3://$BUCKET" --endpoint-url "$ENDPOINT" --summarize --human-readable | tail -10
