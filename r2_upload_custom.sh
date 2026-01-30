#!/bin/bash
# R2 Custom Batch Upload Script
# Uploads specific folders and files to Cloudflare R2 root

export AWS_ACCESS_KEY_ID="7c5480a741d3aa4534ea916d8247e733"
export AWS_SECRET_ACCESS_KEY="2585afc4012be2c91fe125fa4877c44819d72cf16e090bf0cc3b1eff63692988"
ENDPOINT="https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com"
BUCKET="viewerdbx-backup"
BASE="/mnt/c/Users/RoyT6/Downloads"

echo "=============================================="
echo "R2 CUSTOM BATCH UPLOAD - Starting"
echo "=============================================="
echo ""

# List of folders to upload
FOLDERS=(
    "ALGO Engine"
    "AUDIT_LOGS"
    "Credibility"
    "Daily Top 10s"
    "FreshIn"
    "GPU Enablement"
    "MAPIE"
    "Orchestrator"
    "Schema"
    "VBUS"
    "Views TRaining Data"
    "Abstract Data"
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

# Upload parquet files
echo "----------------------------------------------"
echo "Uploading parquet files"
echo "----------------------------------------------"

if [ -f "$BASE/BFD_Star_Schema_V24.00.parquet" ]; then
    aws s3 cp "$BASE/BFD_Star_Schema_V24.00.parquet" "s3://$BUCKET/BFD_Star_Schema_V24.00.parquet" --endpoint-url "$ENDPOINT"
    if [ $? -eq 0 ]; then
        echo "  SUCCESS: BFD_Star_Schema_V24.00.parquet"
    else
        echo "  FAILED: BFD_Star_Schema_V24.00.parquet"
    fi
else
    echo "  SKIPPED: BFD_Star_Schema_V24.00.parquet (file not found)"
fi

if [ -f "$BASE/BFD_V24.03.parquet" ]; then
    aws s3 cp "$BASE/BFD_V24.03.parquet" "s3://$BUCKET/BFD_V24.03.parquet" --endpoint-url "$ENDPOINT"
    if [ $? -eq 0 ]; then
        echo "  SUCCESS: BFD_V24.03.parquet"
    else
        echo "  FAILED: BFD_V24.03.parquet"
    fi
else
    echo "  SKIPPED: BFD_V24.03.parquet (file not found)"
fi

echo ""
echo "=============================================="
echo "R2 CUSTOM BATCH UPLOAD - Complete"
echo "=============================================="

# Show bucket summary
echo ""
echo "Bucket summary:"
aws s3 ls "s3://$BUCKET" --endpoint-url "$ENDPOINT" --summarize --human-readable | tail -5
