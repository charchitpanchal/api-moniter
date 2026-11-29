"""
Automated PostgreSQL Database Backup Script
Dumps database tables, compresses with gzip, and preserves retention.
Usage: python scripts/backup_db.py [--output-dir ./backups] [--retention-days 14]
"""

import os
import sys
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
    # Clean scheme for psycopg2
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

    cmd = (
        f"pg_dump -h {db_host} -p {db_port} -U {db_user} -d {db_name} --clean --if-exists "
        f"| gzip > \"{backup_file}\""
    )

    print(f"[*] Starting backup of '{db_name}' to {backup_file}...")
    try:
        subprocess.run(cmd, shell=True, check=True, env=env)
        file_size_kb = os.path.getsize(backup_file) / 1024
        print(f"[+] Backup completed successfully ({file_size_kb:.2f} KB): {backup_file}")
    except Exception as e:
        print(f"[-] Backup failed: {e}", file=sys.stderr)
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
