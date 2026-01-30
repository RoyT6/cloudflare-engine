#!/bin/bash
# R2 Batch Upload Script
# Uploads specific folders and files to Cloudflare R2

export AWS_ACCESS_KEY_ID="7c5480a741d3aa4534ea916d8247e733"
export AWS_SECRET_ACCESS_KEY="2585afc4012be2c91fe125fa4877c44819d72cf16e090bf0cc3b1eff63692988"
ENDPOINT="https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com"
BUCKET="viewerdbx-backup"
BASE="/mnt/c/Users/RoyT6/Downloads"

echo "=============================================="
echo "R2 BATCH UPLOAD - Starting"
echo "=============================================="
echo ""

# List of folders to upload
FOLDERS=(
    "Abstract Data"
    "ALGO Engine"
    "AUDIT_LOGS"
    "Cloudflare"
    "Components"
    "Credibility"
    "Daily Top 10s"
    "Fresh In!"
    "GPU Enablement"
    "MAPIE"
    "Orchestrator"
    "Replit"
    "Schema"
    "SCHIG"
    "VBUS"
    "Views TRaining Data"
)

# Upload folders
for folder in "${FOLDERS[@]}"; do
    echo "----------------------------------------------"
    echo "Uploading folder: $folder"
    echo "----------------------------------------------"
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
    echo ""
done

# Upload parquet files
echo "----------------------------------------------"
echo "Uploading parquet files"
echo "----------------------------------------------"

aws s3 cp "$BASE/BFD_Star_Schema_V23.81.parquet" "s3://$BUCKET/BFD_Star_Schema_V23.81.parquet" --endpoint-url "$ENDPOINT"
if [ $? -eq 0 ]; then
    echo "  SUCCESS: BFD_Star_Schema_V23.81.parquet"
else
    echo "  FAILED: BFD_Star_Schema_V23.81.parquet"
fi

aws s3 cp "$BASE/BFD_V23.81.parquet" "s3://$BUCKET/BFD_V23.81.parquet" --endpoint-url "$ENDPOINT"
if [ $? -eq 0 ]; then
    echo "  SUCCESS: BFD_V23.81.parquet"
else
    echo "  FAILED: BFD_V23.81.parquet"
fi

echo ""
echo "=============================================="
echo "R2 BATCH UPLOAD - Complete"
echo "=============================================="
