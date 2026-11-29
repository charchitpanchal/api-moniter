"""
PostgreSQL Database Restore Script
Restores database tables from a compressed gzip SQL dump.
Usage: python scripts/restore_db.py <path_to_backup.sql.gz>
"""

import os
import sys
import argparse
import subprocess
from urllib.parse import urlparse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.core.config import settings


def run_restore(backup_file: str):
    if not os.path.exists(backup_file):
        print(f"[-] Error: Backup file '{backup_file}' does not exist.", file=sys.stderr)
        sys.exit(1)

    db_url = settings.database_url
    clean_url = db_url.replace("+psycopg2", "")
    parsed = urlparse(clean_url)

    db_name = parsed.path.lstrip("/")
    db_user = parsed.username or "postgres"
    db_host = parsed.hostname or "localhost"
    db_port = parsed.port or 5432
    db_password = parsed.password or ""

    env = os.environ.copy()
    if db_password:
        env["PGPASSWORD"] = db_password

    cmd = (
        f"gzip -dc \"{backup_file}\" | psql -h {db_host} -p {db_port} -U {db_user} -d {db_name}"
    )

    print(f"[*] Restoring database '{db_name}' from {backup_file}...")
    try:
        subprocess.run(cmd, shell=True, check=True, env=env)
        print(f"[+] Database '{db_name}' restored successfully from {backup_file}.")
    except Exception as e:
        print(f"[-] Restore failed: {e}", file=sys.stderr)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Restore PostgreSQL Database")
    parser.add_argument("backup_file", help="Path to .sql.gz backup file")
    args = parser.parse_args()
    run_restore(args.backup_file)
