"""
Platform Inspection CLI Utility
Run this anytime to see database metrics, registered users, and system status:
    python scripts/inspect_platform.py
"""
import sys
import os

# Add parent directory to path so imports work cleanly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.db.database import SessionLocal
from app.models.user import User
from app.models.auth_session import UserSession
from app.models.monitored_api import MonitoredApi
from app.models.incident import Incident
from app.models.notification import NotificationPreference


def inspect():
    print("\n" + "=" * 60)
    print("      PulseAPI Platform Diagnostic & User Overview")
    print("=" * 60)

    # 1. Database Info
    db_url = settings.database_url
    # Mask password for display
    safe_db_url = db_url
    if "@" in db_url and ":" in db_url.split("@")[0]:
        prefix = db_url.split("@")[0]
        user_part = prefix.split("://")[1].split(":")[0]
        host_part = db_url.split("@")[1]
        safe_db_url = f"postgresql://{user_part}:****@{host_part}"

    print(f"\n[Database Configuration]")
    print(f"  • Database Type: PostgreSQL")
    print(f"  • Connection:    {safe_db_url}")
    print(f"  • Database Name: api_monitor")

    db = SessionLocal()
    try:
        users = db.query(User).order_by(User.id).all()
        sessions = db.query(UserSession).all()
        monitors = db.query(MonitoredApi).all()
        incidents = db.query(Incident).all()

        print(f"\n[System Summary]")
        print(f"  • Total Registered Users:  {len(users)}")
        print(f"  • Active Login Sessions:   {len(sessions)}")
        print(f"  • Total Monitored APIs:    {len(monitors)}")
        print(f"  • Total Incidents Logged:  {len(incidents)}")

        print(f"\n[Registered Users List]")
        print(f"  {'ID':<5} {'Name':<22} {'Email':<38} {'Role':<8} {'Verified':<10} {'Monitors'}")
        print(f"  {'-'*5} {'-'*22} {'-'*38} {'-'*8} {'-'*10} {'-'*8}")

        for u in users:
            user_monitors = [m for m in monitors if m.user_id == u.id]
            verified_str = "Yes" if getattr(u, "is_verified", True) else "No"
            role_str = u.role.value if hasattr(u.role, "value") else str(u.role)
            print(f"  #{u.id:<4} {u.name[:20]:<22} {u.email[:36]:<38} {role_str:<8} {verified_str:<10} {len(user_monitors)}")

        print(f"\n[Notification Channels]")
        print(f"  • Email Provider:       {settings.notification_provider}")
        print(f"  • SMTP Host:            {settings.smtp_host or 'Not configured'}")
        print(f"  • SMTP Sender:          {settings.smtp_user or 'Not configured'}")
        print(f"  • Slack/Discord Alerts: Supported via in-app Webhook settings")

        print("\n" + "=" * 60 + "\n")
    finally:
        db.close()


if __name__ == "__main__":
    inspect()
