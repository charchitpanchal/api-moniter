"""
PostgreSQL Database Restore Script
Restores database tables from a compressed gzip SQL dump.
Usage: python scripts/restore_db.py <path_to_backup.sql.gz> [--target-db <optional_name>]
"""

import os
import sys
import gzip
import argparse
import subprocess
from urllib.parse import urlparse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.core.config import settings


def run_restore(backup_file: str, target_db: str | None = None):
    if not os.path.exists(backup_file):
        print(f"[-] Error: Backup file '{backup_file}' does not exist.", file=sys.stderr)
        sys.exit(1)

    db_url = settings.database_url
    clean_url = db_url.replace("+psycopg2", "")
    parsed = urlparse(clean_url)

    db_name = target_db or parsed.path.lstrip("/")
    db_user = parsed.username or "postgres"
    db_host = parsed.hostname or "localhost"
    db_port = parsed.port or 5432
    db_password = parsed.password or ""

    env = os.environ.copy()
    if db_password:
        env["PGPASSWORD"] = db_password

    cmd = [
        "psql",
        "-h", str(db_host),
        "-p", str(db_port),
        "-U", str(db_user),
        "-d", str(db_name),
    ]

    print(f"[*] Restoring database '{db_name}' from {backup_file}...")
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        with gzip.open(backup_file, "rb") as gz_in:
            while True:
                chunk = gz_in.read(65536)
                if not chunk:
                    break
                proc.stdin.write(chunk)
        stdout, stderr = proc.communicate()
        if proc.returncode != 0:
            err_msg = stderr.decode(errors="replace") if stderr else "Unknown error"
            raise RuntimeError(f"psql returned error code {proc.returncode}: {err_msg}")

        print(f"[+] Database '{db_name}' restored successfully from {backup_file}.")
    except Exception as e:
        print(f"[-] Restore failed: {e}", file=sys.stderr)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Restore PostgreSQL Database")
    parser.add_argument("backup_file", help="Path to .sql.gz backup file")
    parser.add_argument("--target-db", default=None, help="Optional alternative target database name")
    args = parser.parse_args()
    run_restore(args.backup_file, args.target_db)
