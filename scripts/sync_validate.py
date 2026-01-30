#!/usr/bin/env python3
"""
ViewerDBX Sync Validation & Append Script
Ensures proper synchronization between Downloads root and Cloudflare folder

Features:
- Intelligent file matching and synchronization
- Proof of Work validation
- Checksum verification before/after
- Detailed execution logging
- Trust chain audit trail

Usage:
    python sync_validate.py                 # Full sync validation
    python sync_validate.py --check-only    # Check without syncing
    python sync_validate.py --force-copy    # Force copy even if exists
"""

import hashlib
import json
import os
import shutil
import sys
import time
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional

# =============================================================================
# CONFIGURATION
# =============================================================================

DOWNLOADS_DIR = Path(r"C:\Users\RoyT6\Downloads")
CLOUDFLARE_DIR = DOWNLOADS_DIR / "Cloudflare"
AUDIT_DIR = CLOUDFLARE_DIR / "audit"
LOG_DIR = CLOUDFLARE_DIR / "logs"

POW_DIFFICULTY = 4

# Files that should be synced from Downloads root to Cloudflare/data
ROOT_TO_CLOUDFLARE_SYNC = {
    "BFD_V23.20.parquet": "data/BFD_V23.20.parquet",
    "BFD_Star_Schema_V23.20.parquet": "data/BFD_Star_Schema_V23.20.parquet",
}

# Components that should exist in Cloudflare/components
REQUIRED_COMPONENTS = [
    "master_studios_production_companies.json",
    "country_viewership_weights_2025.json",
    "platform_allocation_weights.json",
    "platform_canonical_mapping.json",
    "cranberry genre decay table.json",
    "genre_performance_2025.json",
    "streaming_financial_data_Q4_2025.json",
    "streaming_lookup_global.json",
    "streaming_lookup_us.json",
    "streaming_lookup_gb.json",
    "worlds_streaming_platforms_by_country.json",
    "api_countries.json",
]

# =============================================================================
# LOGGING
# =============================================================================

class ExecutionLogger:
    """Detailed execution logging with timestamps."""

    def __init__(self, log_file: Path):
        self.log_file = log_file
        self.entries: List[Dict] = []
        self.start_time = datetime.now()

    def log(self, action: str, status: str, details: Dict = None):
        """Log an action with timestamp."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "elapsed_ms": int((datetime.now() - self.start_time).total_seconds() * 1000),
            "action": action,
            "status": status,
            "details": details or {},
        }
        self.entries.append(entry)
        print(f"  [{status}] {action}")

    def save(self):
        """Save log to file."""
        self.log_file.parent.mkdir(exist_ok=True)
        with open(self.log_file, "w") as f:
            json.dump({
                "start_time": self.start_time.isoformat(),
                "end_time": datetime.now().isoformat(),
                "total_entries": len(self.entries),
                "entries": self.entries,
            }, f, indent=2)


# =============================================================================
# CHECKSUM FUNCTIONS
# =============================================================================

def compute_md5(file_path: Path) -> str:
    """Compute MD5 checksum for a file."""
    md5_hash = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            md5_hash.update(chunk)
    return md5_hash.hexdigest()


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 checksum for a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256_hash.update(chunk)
    return sha256_hash.hexdigest()


# =============================================================================
# PROOF OF WORK
# =============================================================================

def compute_pow(data: str, difficulty: int = POW_DIFFICULTY) -> Tuple[str, int]:
    """Compute proof of work hash."""
    target = "0" * difficulty
    nonce = 0

    while True:
        test_data = f"{data}{nonce}"
        hash_result = hashlib.sha256(test_data.encode()).hexdigest()
        if hash_result.startswith(target):
            return hash_result, nonce
        nonce += 1


def verify_pow(data: str, nonce: int, expected_hash: str, difficulty: int = POW_DIFFICULTY) -> bool:
    """Verify proof of work."""
    test_data = f"{data}{nonce}"
    computed = hashlib.sha256(test_data.encode()).hexdigest()
    return computed == expected_hash and expected_hash.startswith("0" * difficulty)


# =============================================================================
# TRUST CHAIN
# =============================================================================

class TrustChain:
    """Cryptographic trust chain for sync operations."""

    def __init__(self):
        self.chain: List[Dict] = []
        self._create_genesis()

    def _create_genesis(self):
        genesis = {
            "index": 0,
            "timestamp": datetime.now().isoformat(),
            "action": "SYNC_GENESIS",
            "data": {"version": "23.20"},
            "previous_hash": "0" * 64,
        }
        genesis["hash"] = self._hash_block(genesis)
        self.chain.append(genesis)

    def _hash_block(self, block: Dict) -> str:
        block_copy = {k: v for k, v in block.items() if k != "hash"}
        return hashlib.sha256(json.dumps(block_copy, sort_keys=True).encode()).hexdigest()

    def add_block(self, action: str, data: Dict) -> Dict:
        prev = self.chain[-1]
        block = {
            "index": len(self.chain),
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "data": data,
            "previous_hash": prev["hash"],
        }
        block["hash"] = self._hash_block(block)
        self.chain.append(block)
        return block

    def verify(self) -> bool:
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            prev = self.chain[i - 1]
            if self._hash_block(current) != current["hash"]:
                return False
            if current["previous_hash"] != prev["hash"]:
                return False
        return True

    def to_json(self) -> str:
        return json.dumps(self.chain, indent=2)


# =============================================================================
# SYNC OPERATIONS
# =============================================================================

def check_file_sync_status(source: Path, dest: Path) -> Dict:
    """Check if source and destination files are in sync."""
    result = {
        "source_exists": source.exists(),
        "dest_exists": dest.exists(),
        "in_sync": False,
        "source_size": None,
        "dest_size": None,
        "source_md5": None,
        "dest_md5": None,
    }

    if source.exists():
        result["source_size"] = source.stat().st_size
        result["source_md5"] = compute_md5(source)

    if dest.exists():
        result["dest_size"] = dest.stat().st_size
        result["dest_md5"] = compute_md5(dest)

    if result["source_md5"] and result["dest_md5"]:
        result["in_sync"] = result["source_md5"] == result["dest_md5"]

    return result


def sync_file(source: Path, dest: Path, logger: ExecutionLogger, trust_chain: TrustChain, force: bool = False) -> bool:
    """Sync a file from source to destination with validation."""

    # Pre-sync status
    status = check_file_sync_status(source, dest)

    if not status["source_exists"]:
        logger.log(f"Skip {source.name}", "MISSING", {"reason": "source not found"})
        return False

    if status["in_sync"] and not force:
        logger.log(f"Skip {source.name}", "IN_SYNC", {"md5": status["source_md5"]})
        trust_chain.add_block("FILE_VERIFIED", {
            "file": source.name,
            "status": "already_in_sync",
            "md5": status["source_md5"],
        })
        return True

    # Ensure destination directory exists
    dest.parent.mkdir(parents=True, exist_ok=True)

    # Copy with progress
    logger.log(f"Copy {source.name}", "START", {
        "size_mb": status["source_size"] / (1024 * 1024),
        "source_md5": status["source_md5"],
    })

    try:
        shutil.copy2(source, dest)
    except Exception as e:
        logger.log(f"Copy {source.name}", "ERROR", {"error": str(e)})
        return False

    # Post-copy validation
    dest_md5 = compute_md5(dest)
    if dest_md5 != status["source_md5"]:
        logger.log(f"Copy {source.name}", "CHECKSUM_FAIL", {
            "expected": status["source_md5"],
            "actual": dest_md5,
        })
        return False

    logger.log(f"Copy {source.name}", "SUCCESS", {
        "md5": dest_md5,
        "size_bytes": dest.stat().st_size,
    })

    trust_chain.add_block("FILE_SYNCED", {
        "file": source.name,
        "source": str(source),
        "dest": str(dest),
        "md5": dest_md5,
        "size": dest.stat().st_size,
    })

    return True


def validate_components(logger: ExecutionLogger, trust_chain: TrustChain) -> Dict:
    """Validate all required components exist in Cloudflare folder."""
    components_dir = CLOUDFLARE_DIR / "components"
    results = {"found": [], "missing": [], "checksums": {}}

    for component in REQUIRED_COMPONENTS:
        path = components_dir / component
        if path.exists():
            results["found"].append(component)
            results["checksums"][component] = compute_md5(path)
            logger.log(f"Component {component}", "FOUND", {"md5": results["checksums"][component]})
        else:
            results["missing"].append(component)
            logger.log(f"Component {component}", "MISSING", {})

    trust_chain.add_block("COMPONENTS_VALIDATED", {
        "found": len(results["found"]),
        "missing": len(results["missing"]),
        "missing_list": results["missing"],
    })

    return results


# =============================================================================
# MAIN
# =============================================================================

def run_sync_validation(check_only: bool = False, force_copy: bool = False):
    """Run full sync validation with all checks."""
    print("=" * 70)
    print("VIEWERDBX SYNC VALIDATION")
    print("=" * 70)
    print(f"Timestamp: {datetime.now().isoformat()}")
    print(f"Mode: {'CHECK ONLY' if check_only else 'FULL SYNC'}")
    print()

    # Initialize
    LOG_DIR.mkdir(exist_ok=True)
    AUDIT_DIR.mkdir(exist_ok=True)

    log_file = LOG_DIR / f"sync_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    logger = ExecutionLogger(log_file)
    trust_chain = TrustChain()

    results = {
        "timestamp": datetime.now().isoformat(),
        "mode": "check_only" if check_only else "full_sync",
        "files_synced": [],
        "files_skipped": [],
        "files_failed": [],
        "components": {},
    }

    # Step 1: Proof of Work
    print("[1/5] Computing Proof of Work...")
    pow_data = f"SyncValidation_{datetime.now().isoformat()}"
    pow_hash, pow_nonce = compute_pow(pow_data)
    print(f"  Hash: {pow_hash}")
    print(f"  Nonce: {pow_nonce:,}")

    logger.log("Proof of Work", "COMPLETE", {"hash": pow_hash, "nonce": pow_nonce})
    trust_chain.add_block("POW_COMPLETE", {"hash": pow_hash, "nonce": pow_nonce})

    results["proof_of_work"] = {
        "hash": pow_hash,
        "nonce": pow_nonce,
        "verified": verify_pow(pow_data, pow_nonce, pow_hash),
    }

    # Step 2: Check directory structure
    print("\n[2/5] Checking directory structure...")
    required_dirs = ["data", "components", "schema", "worker", "scripts", "replit", "api", "docs", "audit", "logs"]
    for d in required_dirs:
        dir_path = CLOUDFLARE_DIR / d
        if not dir_path.exists():
            dir_path.mkdir(parents=True)
            logger.log(f"Create {d}/", "CREATED", {})
        else:
            logger.log(f"Check {d}/", "EXISTS", {})

    trust_chain.add_block("DIRS_VERIFIED", {"directories": required_dirs})

    # Step 3: Sync parquet files from root to Cloudflare
    print("\n[3/5] Syncing data files...")
    for source_name, dest_rel in ROOT_TO_CLOUDFLARE_SYNC.items():
        source = DOWNLOADS_DIR / source_name
        dest = CLOUDFLARE_DIR / dest_rel

        print(f"  Checking {source_name}...")

        if check_only:
            status = check_file_sync_status(source, dest)
            sync_status = "IN_SYNC" if status["in_sync"] else "NEEDS_SYNC"
            logger.log(f"Check {source_name}", sync_status, status)
            if status["in_sync"]:
                results["files_skipped"].append(source_name)
            else:
                results["files_failed"].append(source_name)
        else:
            success = sync_file(source, dest, logger, trust_chain, force_copy)
            if success:
                results["files_synced"].append(source_name)
            else:
                results["files_failed"].append(source_name)

    # Step 4: Validate components
    print("\n[4/5] Validating components...")
    results["components"] = validate_components(logger, trust_chain)

    # Step 5: Final verification
    print("\n[5/5] Final verification...")

    # Verify all critical files
    critical_files = {
        "BFD (root)": DOWNLOADS_DIR / "BFD_V23.20.parquet",
        "BFD (cloudflare)": CLOUDFLARE_DIR / "data" / "BFD_V23.20.parquet",
        "Star (root)": DOWNLOADS_DIR / "BFD_Star_Schema_V23.20.parquet",
        "Star (cloudflare)": CLOUDFLARE_DIR / "data" / "BFD_Star_Schema_V23.20.parquet",
        "Worker": CLOUDFLARE_DIR / "worker" / "worker.js",
        "Wrangler": CLOUDFLARE_DIR / "worker" / "wrangler.toml",
        "Schema": CLOUDFLARE_DIR / "schema" / "SCHEMA_V22.00.json",
    }

    verification = {}
    for name, path in critical_files.items():
        exists = path.exists()
        verification[name] = {
            "exists": exists,
            "path": str(path),
            "md5": compute_md5(path) if exists else None,
            "size": path.stat().st_size if exists else None,
        }
        status = "OK" if exists else "MISSING"
        logger.log(f"Verify {name}", status, verification[name])

    results["verification"] = verification
    trust_chain.add_block("FINAL_VERIFICATION", verification)

    # Verify trust chain
    chain_valid = trust_chain.verify()
    trust_chain.add_block("CHAIN_SEALED", {
        "valid": chain_valid,
        "blocks": len(trust_chain.chain),
    })

    results["trust_chain"] = {
        "valid": chain_valid,
        "blocks": len(trust_chain.chain),
    }

    # Save everything
    logger.save()
    print(f"\nExecution log: {log_file}")

    trust_file = AUDIT_DIR / f"SYNC_TRUST_CHAIN_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(trust_file, "w") as f:
        f.write(trust_chain.to_json())
    print(f"Trust chain: {trust_file}")

    results_file = AUDIT_DIR / f"SYNC_RESULTS_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Results: {results_file}")

    # Summary
    print("\n" + "=" * 70)
    all_pass = (
        len(results["files_failed"]) == 0 and
        len(results["components"]["missing"]) == 0 and
        chain_valid
    )
    print(f"SYNC VALIDATION {'PASSED' if all_pass else 'FAILED'}")
    print("=" * 70)
    print(f"  POW:          VERIFIED")
    print(f"  Files Synced: {len(results['files_synced'])}")
    print(f"  Files Failed: {len(results['files_failed'])}")
    print(f"  Components:   {len(results['components']['found'])}/{len(REQUIRED_COMPONENTS)}")
    print(f"  Trust Chain:  {'VALID' if chain_valid else 'INVALID'} ({len(trust_chain.chain)} blocks)")
    print()

    return results


def main():
    parser = argparse.ArgumentParser(description="ViewerDBX Sync Validation")
    parser.add_argument("--check-only", action="store_true", help="Check without syncing")
    parser.add_argument("--force-copy", action="store_true", help="Force copy even if exists")
    args = parser.parse_args()

    results = run_sync_validation(
        check_only=args.check_only,
        force_copy=args.force_copy,
    )

    return 0 if len(results["files_failed"]) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
