"""
Automated PostgreSQL Database Backup Script
Dumps database tables, compresses with built-in gzip, and preserves retention.
Usage: python scripts/backup_db.py [--output-dir ./backups] [--retention-days 14]
"""

import os
import sys
import gzip
import argparse
import subprocess
from datetime import datetime, timezone
from urllib.parse import urlparse

# Add parent directory to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.core.config import settings


def run_backup(output_dir: str = "backups", retention_days: int = 14) -> str:
    os.makedirs(output_dir, exist_ok=True)
    db_url = settings.database_url
    clean_url = db_url.replace("+psycopg2", "")
    parsed = urlparse(clean_url)

    db_name = parsed.path.lstrip("/")
    db_user = parsed.username or "postgres"
    db_host = parsed.hostname or "localhost"
    db_port = parsed.port or 5432
    db_password = parsed.password or ""

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_file = os.path.join(output_dir, f"{db_name}_backup_{timestamp}.sql.gz")

    env = os.environ.copy()
    if db_password:
        env["PGPASSWORD"] = db_password

    cmd = [
        "pg_dump",
        "-h", str(db_host),
        "-p", str(db_port),
        "-U", str(db_user),
        "-d", str(db_name),
        "--clean",
        "--if-exists",
    ]

    print(f"[*] Starting backup of '{db_name}' to {backup_file}...")
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        with gzip.open(backup_file, "wb") as gz_out:
            while True:
                chunk = proc.stdout.read(65536)
                if not chunk:
                    break
                gz_out.write(chunk)
        stdout, stderr = proc.communicate()
        if proc.returncode != 0:
            err_msg = stderr.decode(errors="replace") if stderr else "Unknown error"
            raise RuntimeError(f"pg_dump returned error code {proc.returncode}: {err_msg}")

        file_size_kb = os.path.getsize(backup_file) / 1024
        print(f"[+] Backup completed successfully ({file_size_kb:.2f} KB): {backup_file}")
    except Exception as e:
        print(f"[-] Backup failed: {e}", file=sys.stderr)
        if os.path.exists(backup_file):
            os.remove(backup_file)
        raise

    # Cleanup backups older than retention_days
    cutoff = datetime.now(timezone.utc).timestamp() - (retention_days * 86400)
    for fname in os.listdir(output_dir):
        fpath = os.path.join(output_dir, fname)
        if os.path.isfile(fpath) and fname.endswith(".sql.gz"):
            if os.path.getmtime(fpath) < cutoff:
                os.remove(fpath)
                print(f"[*] Removed expired backup: {fname}")

    return backup_file


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backup PostgreSQL Database")
    parser.add_argument("--output-dir", default="backups", help="Target backup directory")
    parser.add_argument("--retention-days", type=int, default=14, help="Days to retain backups")
    args = parser.parse_args()
    run_backup(args.output_dir, args.retention_days)
