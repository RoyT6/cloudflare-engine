#!/usr/bin/env python3
"""
ViewerDBX Integrity Audit System
Validates file integrity with:
- Proof of Work (SHA-256 with difficulty)
- MD5/SHA-256 checksum validation
- Execution logging
- Trust chain audit trail

Usage:
    python integrity_audit.py                    # Full audit
    python integrity_audit.py --verify           # Verify existing audit
    python integrity_audit.py --generate-checksums  # Generate checksums only
"""

import hashlib
import json
import os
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

# Proof of Work difficulty (number of leading zeros in hash)
POW_DIFFICULTY = 4  # 0000xxxx...

# Critical files that MUST be validated
CRITICAL_FILES = {
    # Core databases
    "BFD_V27.54.parquet": DOWNLOADS_DIR / "BFD_V27.54.parquet",
    "BFD_Star_Schema_V27.54.parquet": DOWNLOADS_DIR / "BFD_Star_Schema_V27.54.parquet",

    # Cloudflare copies
    "CF_BFD_V27.54.parquet": CLOUDFLARE_DIR / "data" / "BFD_V27.54.parquet",
    "CF_Star_Schema_V23.20.parquet": CLOUDFLARE_DIR / "data" / "BFD_Star_Schema_V27.54.parquet",
    "CF_Sample_10K.parquet": CLOUDFLARE_DIR / "data" / "BFD_SAMPLE_10K.parquet",

    # Critical components
    "studios_json": CLOUDFLARE_DIR / "components" / "master_studios_production_companies.json",
    "countries_json": CLOUDFLARE_DIR / "components" / "country_viewership_weights_2025.json",
    "platforms_json": CLOUDFLARE_DIR / "components" / "platform_allocation_weights.json",
    "decay_json": CLOUDFLARE_DIR / "components" / "cranberry genre decay table.json",

    # Schema
    "schema_v22": CLOUDFLARE_DIR / "schema" / "SCHEMA_V22.00.json",

    # Worker
    "worker_js": CLOUDFLARE_DIR / "worker" / "worker.js",
    "wrangler_toml": CLOUDFLARE_DIR / "worker" / "wrangler.toml",

    # Documentation
    "deployment_md": CLOUDFLARE_DIR / "DEPLOYMENT.md",
    "readme_md": CLOUDFLARE_DIR / "README.md",
}

# Required directories that must exist
REQUIRED_DIRS = [
    "Cloudflare/data",
    "Cloudflare/components",
    "Cloudflare/schema",
    "Cloudflare/worker",
    "Cloudflare/scripts",
    "Cloudflare/replit",
    "Cloudflare/api",
    "Cloudflare/docs",
    "Cloudflare/audit",
]

# =============================================================================
# PROOF OF WORK
# =============================================================================

def compute_proof_of_work(data: str, difficulty: int = POW_DIFFICULTY) -> Tuple[str, int]:
    """
    Compute proof of work hash with required difficulty.
    Returns (hash, nonce) tuple.
    """
    target = "0" * difficulty
    nonce = 0

    while True:
        test_data = f"{data}{nonce}"
        hash_result = hashlib.sha256(test_data.encode()).hexdigest()

        if hash_result.startswith(target):
            return hash_result, nonce

        nonce += 1

        # Progress indicator every 100k attempts
        if nonce % 100000 == 0:
            print(f"    POW attempt {nonce:,}...", end="\r")


def verify_proof_of_work(data: str, nonce: int, expected_hash: str, difficulty: int = POW_DIFFICULTY) -> bool:
    """Verify a proof of work hash."""
    test_data = f"{data}{nonce}"
    computed_hash = hashlib.sha256(test_data.encode()).hexdigest()
    return computed_hash == expected_hash and expected_hash.startswith("0" * difficulty)


# =============================================================================
# CHECKSUM FUNCTIONS
# =============================================================================

def compute_file_checksums(file_path: Path) -> Dict[str, str]:
    """Compute MD5 and SHA-256 checksums for a file."""
    md5_hash = hashlib.md5()
    sha256_hash = hashlib.sha256()

    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            md5_hash.update(chunk)
            sha256_hash.update(chunk)

    return {
        "md5": md5_hash.hexdigest(),
        "sha256": sha256_hash.hexdigest(),
        "size": file_path.stat().st_size,
        "modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
    }


def compute_directory_hash(dir_path: Path) -> str:
    """Compute a hash representing all files in a directory."""
    hash_input = []

    for file_path in sorted(dir_path.rglob("*")):
        if file_path.is_file():
            rel_path = file_path.relative_to(dir_path)
            file_hash = hashlib.md5(open(file_path, "rb").read()).hexdigest()
            hash_input.append(f"{rel_path}:{file_hash}")

    combined = "\n".join(hash_input)
    return hashlib.sha256(combined.encode()).hexdigest()


# =============================================================================
# TRUST CHAIN
# =============================================================================

class TrustChain:
    """Cryptographic trust chain for audit trail."""

    def __init__(self):
        self.chain: List[Dict] = []
        self.genesis_hash = self._create_genesis()

    def _create_genesis(self) -> str:
        """Create genesis block."""
        genesis = {
            "index": 0,
            "timestamp": datetime.now().isoformat(),
            "action": "GENESIS",
            "data": {
                "platform": "ViewerDBX",
                "version": "23.20",
                "audit_type": "integrity_validation",
            },
            "previous_hash": "0" * 64,
        }
        genesis["hash"] = self._compute_block_hash(genesis)
        self.chain.append(genesis)
        return genesis["hash"]

    def _compute_block_hash(self, block: Dict) -> str:
        """Compute hash for a block."""
        block_copy = {k: v for k, v in block.items() if k != "hash"}
        block_string = json.dumps(block_copy, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()

    def add_block(self, action: str, data: Dict) -> Dict:
        """Add a new block to the chain."""
        previous_block = self.chain[-1]
        new_block = {
            "index": len(self.chain),
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "data": data,
            "previous_hash": previous_block["hash"],
        }
        new_block["hash"] = self._compute_block_hash(new_block)
        self.chain.append(new_block)
        return new_block

    def verify_chain(self) -> Tuple[bool, Optional[str]]:
        """Verify the integrity of the trust chain."""
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]

            # Verify hash
            computed_hash = self._compute_block_hash(current)
            if computed_hash != current["hash"]:
                return False, f"Block {i} hash mismatch"

            # Verify chain link
            if current["previous_hash"] != previous["hash"]:
                return False, f"Block {i} chain link broken"

        return True, None

    def to_json(self) -> str:
        """Export chain as JSON."""
        return json.dumps(self.chain, indent=2)


# =============================================================================
# AUDIT FUNCTIONS
# =============================================================================

def validate_directory_structure() -> Tuple[bool, List[str]]:
    """Validate required directory structure exists."""
    missing = []

    for dir_path in REQUIRED_DIRS:
        full_path = DOWNLOADS_DIR / dir_path
        if not full_path.exists():
            missing.append(dir_path)

    return len(missing) == 0, missing


def validate_critical_files() -> Tuple[Dict[str, Dict], List[str]]:
    """Validate all critical files exist and compute checksums."""
    checksums = {}
    missing = []

    for name, path in CRITICAL_FILES.items():
        if path.exists():
            checksums[name] = {
                "path": str(path),
                **compute_file_checksums(path),
            }
        else:
            missing.append(name)

    return checksums, missing


def validate_cloudflare_data_matches_downloads() -> Tuple[bool, Dict]:
    """Verify Cloudflare folder data matches Downloads root."""
    results = {}

    # Check BFD
    root_bfd = DOWNLOADS_DIR / "BFD_V27.54.parquet"
    cf_bfd = CLOUDFLARE_DIR / "data" / "BFD_V27.54.parquet"

    if root_bfd.exists() and cf_bfd.exists():
        root_md5 = hashlib.md5(open(root_bfd, "rb").read()).hexdigest()
        cf_md5 = hashlib.md5(open(cf_bfd, "rb").read()).hexdigest()
        results["BFD_V23.20"] = {
            "match": root_md5 == cf_md5,
            "root_md5": root_md5,
            "cloudflare_md5": cf_md5,
        }

    # Check Star Schema
    root_star = DOWNLOADS_DIR / "BFD_Star_Schema_V27.54.parquet"
    cf_star = CLOUDFLARE_DIR / "data" / "BFD_Star_Schema_V27.54.parquet"

    if root_star.exists() and cf_star.exists():
        root_md5 = hashlib.md5(open(root_star, "rb").read()).hexdigest()
        cf_md5 = hashlib.md5(open(cf_star, "rb").read()).hexdigest()
        results["Star_Schema_V23.20"] = {
            "match": root_md5 == cf_md5,
            "root_md5": root_md5,
            "cloudflare_md5": cf_md5,
        }

    all_match = all(r.get("match", False) for r in results.values())
    return all_match, results


# =============================================================================
# MAIN AUDIT
# =============================================================================

def run_full_audit() -> Dict:
    """Run complete integrity audit with all validations."""
    print("=" * 70)
    print("VIEWERDBX INTEGRITY AUDIT")
    print("=" * 70)
    print(f"Timestamp: {datetime.now().isoformat()}")
    print(f"POW Difficulty: {POW_DIFFICULTY} leading zeros")
    print()

    # Initialize trust chain
    trust_chain = TrustChain()
    audit_results = {
        "timestamp": datetime.now().isoformat(),
        "version": "23.20",
        "pow_difficulty": POW_DIFFICULTY,
    }

    # Step 1: Proof of Work
    print("[1/6] Computing Proof of Work...")
    pow_data = f"ViewerDBX_Audit_{datetime.now().isoformat()}"
    start_time = time.time()
    pow_hash, pow_nonce = compute_proof_of_work(pow_data)
    pow_time = time.time() - start_time
    print(f"  POW Hash:  {pow_hash}")
    print(f"  Nonce:     {pow_nonce:,}")
    print(f"  Time:      {pow_time:.2f}s")

    audit_results["proof_of_work"] = {
        "data": pow_data,
        "hash": pow_hash,
        "nonce": pow_nonce,
        "time_seconds": pow_time,
        "verified": verify_proof_of_work(pow_data, pow_nonce, pow_hash),
    }

    trust_chain.add_block("POW_COMPLETE", {
        "hash": pow_hash,
        "nonce": pow_nonce,
        "difficulty": POW_DIFFICULTY,
    })

    # Step 2: Directory Structure
    print("\n[2/6] Validating directory structure...")
    dirs_valid, missing_dirs = validate_directory_structure()
    print(f"  Status: {'PASS' if dirs_valid else 'FAIL'}")
    if missing_dirs:
        print(f"  Missing: {missing_dirs}")

    audit_results["directory_structure"] = {
        "valid": dirs_valid,
        "missing": missing_dirs,
        "required": REQUIRED_DIRS,
    }

    trust_chain.add_block("DIRS_VALIDATED", {
        "valid": dirs_valid,
        "missing_count": len(missing_dirs),
    })

    # Step 3: Critical Files
    print("\n[3/6] Validating critical files...")
    checksums, missing_files = validate_critical_files()
    print(f"  Files found:   {len(checksums)}")
    print(f"  Files missing: {len(missing_files)}")
    if missing_files:
        print(f"  Missing: {missing_files}")

    audit_results["critical_files"] = {
        "checksums": checksums,
        "missing": missing_files,
        "total_expected": len(CRITICAL_FILES),
        "total_found": len(checksums),
    }

    trust_chain.add_block("FILES_VALIDATED", {
        "found": len(checksums),
        "missing": len(missing_files),
        "files": list(checksums.keys()),
    })

    # Step 4: Data Consistency
    print("\n[4/6] Validating data consistency...")
    data_matches, match_results = validate_cloudflare_data_matches_downloads()
    print(f"  Status: {'PASS' if data_matches else 'FAIL'}")
    for name, result in match_results.items():
        status = "MATCH" if result["match"] else "MISMATCH"
        print(f"    {name}: {status}")

    audit_results["data_consistency"] = {
        "all_match": data_matches,
        "comparisons": match_results,
    }

    trust_chain.add_block("DATA_CONSISTENCY", {
        "all_match": data_matches,
        "comparisons": list(match_results.keys()),
    })

    # Step 5: Cloudflare Directory Hash
    print("\n[5/6] Computing Cloudflare directory hash...")
    cf_dir_hash = compute_directory_hash(CLOUDFLARE_DIR)
    print(f"  Hash: {cf_dir_hash}")

    audit_results["cloudflare_hash"] = cf_dir_hash

    trust_chain.add_block("CLOUDFLARE_HASH", {
        "directory": str(CLOUDFLARE_DIR),
        "hash": cf_dir_hash,
    })

    # Step 6: Trust Chain Verification
    print("\n[6/6] Verifying trust chain...")
    chain_valid, chain_error = trust_chain.verify_chain()
    print(f"  Status: {'VALID' if chain_valid else 'INVALID'}")
    print(f"  Blocks: {len(trust_chain.chain)}")
    if chain_error:
        print(f"  Error: {chain_error}")

    audit_results["trust_chain"] = {
        "valid": chain_valid,
        "blocks": len(trust_chain.chain),
        "error": chain_error,
        "chain": trust_chain.chain,
    }

    # Final status
    all_pass = (
        audit_results["proof_of_work"]["verified"] and
        dirs_valid and
        len(missing_files) == 0 and
        data_matches and
        chain_valid
    )

    audit_results["status"] = "PASS" if all_pass else "FAIL"

    # Save results
    AUDIT_DIR.mkdir(exist_ok=True)

    audit_file = AUDIT_DIR / f"AUDIT_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(audit_file, "w") as f:
        json.dump(audit_results, f, indent=2)
    print(f"\nAudit saved: {audit_file}")

    trust_file = AUDIT_DIR / f"TRUST_CHAIN_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(trust_file, "w") as f:
        f.write(trust_chain.to_json())
    print(f"Trust chain saved: {trust_file}")

    # Summary
    print("\n" + "=" * 70)
    print(f"AUDIT {'PASSED' if all_pass else 'FAILED'}")
    print("=" * 70)
    print(f"  POW:              {'PASS' if audit_results['proof_of_work']['verified'] else 'FAIL'}")
    print(f"  Directories:      {'PASS' if dirs_valid else 'FAIL'}")
    print(f"  Critical Files:   {len(checksums)}/{len(CRITICAL_FILES)}")
    print(f"  Data Consistency: {'PASS' if data_matches else 'FAIL'}")
    print(f"  Trust Chain:      {'VALID' if chain_valid else 'INVALID'}")
    print()

    return audit_results


def verify_existing_audit(audit_file: Path) -> bool:
    """Verify an existing audit file."""
    print(f"Verifying audit: {audit_file}")

    with open(audit_file) as f:
        audit = json.load(f)

    # Verify POW
    pow_data = audit["proof_of_work"]
    pow_valid = verify_proof_of_work(
        pow_data["data"],
        pow_data["nonce"],
        pow_data["hash"],
        audit["pow_difficulty"]
    )
    print(f"  POW: {'VALID' if pow_valid else 'INVALID'}")

    # Verify trust chain
    chain = TrustChain()
    chain.chain = audit["trust_chain"]["chain"]
    chain_valid, error = chain.verify_chain()
    print(f"  Trust Chain: {'VALID' if chain_valid else 'INVALID'}")

    return pow_valid and chain_valid


# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="ViewerDBX Integrity Audit")
    parser.add_argument("--verify", type=str, help="Verify existing audit file")
    parser.add_argument("--generate-checksums", action="store_true", help="Generate checksums only")
    args = parser.parse_args()

    if args.verify:
        audit_file = Path(args.verify)
        if not audit_file.exists():
            print(f"Error: Audit file not found: {audit_file}")
            return 1
        return 0 if verify_existing_audit(audit_file) else 1

    if args.generate_checksums:
        print("Generating checksums for critical files...")
        checksums, missing = validate_critical_files()
        for name, data in checksums.items():
            print(f"\n{name}:")
            print(f"  Path:   {data['path']}")
            print(f"  MD5:    {data['md5']}")
            print(f"  SHA256: {data['sha256']}")
            print(f"  Size:   {data['size']:,} bytes")
        return 0

    # Full audit
    results = run_full_audit()
    return 0 if results["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
