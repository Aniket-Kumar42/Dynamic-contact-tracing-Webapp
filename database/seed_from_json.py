"""Seed MySQL tables from database/sample_data.json (idempotent)."""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import Config
from backend.database.connection import DatabaseManager
from backend.database.repository import ContactTracingRepository


def seed(data_path: Path) -> None:
    payload = json.loads(data_path.read_text(encoding="utf-8"))
    users = payload.get("users", {})
    messages = payload.get("messages", [])

    db = DatabaseManager(Config())
    db.ensure_schema()
    repo = ContactTracingRepository(db)

    created_users = 0
    status_updates = {}
    for uid, info in users.items():
        if not repo.get_user(uid):
            repo.create_user(
                user_id=uid,
                name=info["name"],
                age=int(info["age"]),
                location=info.get("location", ""),
            )
            created_users += 1
        if info.get("status") in {"healthy", "exposed", "infected"}:
            status_updates[uid] = info["status"]

    repo.apply_status_updates(status_updates)

    for uid, info in users.items():
        contacts = info.get("contacts", [])
        if contacts:
            repo.add_contacts(uid, contacts)

    inserted_messages = 0
    for msg in messages:
        rid = msg.get("recipient_id")
        if rid and repo.get_user(rid) and not repo.get_messages(rid):
            repo.create_alerts(
                sender_id=msg.get("sender_id") or rid,
                recipient_ids=[rid],
                message=msg["message"],
            )
            inserted_messages += 1

    print(
        f"Seed complete: {created_users} new users inserted, "
        f"{len(users)} user statuses synced, {inserted_messages} alert messages added."
    )


if __name__ == "__main__":
    seed(PROJECT_ROOT / "database" / "sample_data.json")
