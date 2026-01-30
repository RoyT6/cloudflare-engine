#!/bin/bash
export AWS_ACCESS_KEY_ID="7c5480a741d3aa4534ea916d8247e733"
export AWS_SECRET_ACCESS_KEY="2585afc4012be2c91fe125fa4877c44819d72cf16e090bf0cc3b1eff63692988"
ENDPOINT="https://410d8a36762e8080b6e63e29382c460b.r2.cloudflarestorage.com"
BUCKET="viewerdbx-backup"
BASE="/mnt/c/Users/RoyT6/Downloads"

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

echo "=============================================="
echo "R2 V26 BATCH UPLOAD"
echo "=============================================="

for folder in "${FOLDERS[@]}"; do
    echo "----------------------------------------------"
    echo "Uploading: $folder"
    if [ -d "$BASE/$folder" ]; then
        aws s3 sync "$BASE/$folder" "s3://$BUCKET/$folder" \
            --endpoint-url "$ENDPOINT" \
            --exclude ".git/*" \
            --exclude "__pycache__/*" \
            --exclude ".claude/*" \
            --exclude "node_modules/*" \
            --exclude "*.pyc" \
            --exclude "*.tmp" \
            --exclude "Thumbs.db"
        echo "  DONE: $folder"
    else
        echo "  SKIP: $folder (not found)"
    fi
done

echo "----------------------------------------------"
echo "Uploading individual files..."
echo "----------------------------------------------"

[ -f "$BASE/BFD_V26.00.parquet" ] && aws s3 cp "$BASE/BFD_V26.00.parquet" "s3://$BUCKET/BFD_V26.00.parquet" --endpoint-url "$ENDPOINT" && echo "DONE: BFD_V26.00.parquet"
[ -f "$BASE/BFD_V26.01.parquet" ] && aws s3 cp "$BASE/BFD_V26.01.parquet" "s3://$BUCKET/BFD_V26.01.parquet" --endpoint-url "$ENDPOINT" && echo "DONE: BFD_V26.01.parquet"
[ -f "$BASE/BFD_V26.00_perf.txt" ] && aws s3 cp "$BASE/BFD_V26.00_perf.txt" "s3://$BUCKET/BFD_V26.00_perf.txt" --endpoint-url "$ENDPOINT" && echo "DONE: BFD_V26.00_perf.txt"

echo "=============================================="
echo "UPLOAD COMPLETE"
echo "=============================================="
aws s3 ls "s3://$BUCKET" --endpoint-url "$ENDPOINT" --summarize --human-readable | tail -10
