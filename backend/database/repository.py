"""MySQL data access repository for users, contact edges, and alert messages."""

from typing import Any, Dict, Iterable, List, Optional, Tuple

from backend.database.connection import DatabaseManager


class ContactTracingRepository:
    """Encapsulates all SQL queries against the contact_tracing MySQL schema."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db = db_manager

    def ping(self) -> bool:
        """Verify database connectivity."""
        with self.db.connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
        return True

    def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a single user row by ID, or None if not found."""
        with self.db.connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT id, name, age, location, status, created_at, updated_at "
                "FROM users WHERE id = %s",
                (user_id,),
            )
            row = cursor.fetchone()
            cursor.close()
            return row

    def create_user(self, user_id: str, name: str, age: int, location: str = "") -> None:
        """Insert a new healthy user into the database."""
        with self.db.connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (id, name, age, location, status) VALUES (%s, %s, %s, %s, 'healthy')",
                (user_id, name, age, location),
            )
            conn.commit()
            cursor.close()

    def get_direct_contacts(self, user_id: str) -> List[str]:
        """Return a sorted list of direct contact IDs for a user."""
        with self.db.connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT contact_id FROM contacts WHERE user_id = %s ORDER BY contact_id",
                (user_id,),
            )
            contacts = [row[0] for row in cursor.fetchall()]
            cursor.close()
            return contacts

    def get_all_graph_users(self) -> Dict[str, Dict[str, Any]]:
        """Load all users and their adjacency lists as a dictionary keyed by user ID."""
        with self.db.connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT id, name, age, location, status FROM users")
            user_rows = cursor.fetchall()

            users: Dict[str, Dict[str, Any]] = {
                row["id"]: {
                    "name": row["name"],
                    "age": int(row["age"]),
                    "location": row["location"] or "",
                    "status": row["status"],
                    "contacts": [],
                }
                for row in user_rows
            }

            cursor.execute("SELECT user_id, contact_id FROM contacts ORDER BY user_id, contact_id")
            for edge in cursor.fetchall():
                uid = edge["user_id"]
                cid = edge["contact_id"]
                if uid in users and cid in users:
                    users[uid]["contacts"].append(cid)

            cursor.close()
            return users

    def add_contacts(self, user_id: str, contact_ids: Iterable[str]) -> Tuple[List[str], List[str]]:
        """Create bidirectional contact edges for valid existing target IDs.

        Returns:
            A tuple of (added_contact_ids, missing_contact_ids).
        """
        candidates = [cid for cid in dict.fromkeys(contact_ids) if cid and cid != user_id]
        if not candidates:
            return [], []

        with self.db.connection() as conn:
            cursor = conn.cursor()
            placeholders = ", ".join(["%s"] * len(candidates))
            cursor.execute(
                f"SELECT id FROM users WHERE id IN ({placeholders})",
                tuple(candidates),
            )
            existing = {row[0] for row in cursor.fetchall()}

            added = [cid for cid in candidates if cid in existing]
            missing = [cid for cid in candidates if cid not in existing]

            if added:
                edge_pairs: List[Tuple[str, str]] = []
                for cid in added:
                    edge_pairs.append((user_id, cid))
                    edge_pairs.append((cid, user_id))
                cursor.executemany(
                    "INSERT IGNORE INTO contacts (user_id, contact_id) VALUES (%s, %s)",
                    edge_pairs,
                )
                conn.commit()

            cursor.close()
            return added, missing

    def remove_contacts(self, user_id: str, contact_ids: Iterable[str]) -> List[str]:
        """Delete bidirectional contact edges between user_id and each contact_id."""
        targets = [cid for cid in dict.fromkeys(contact_ids) if cid and cid != user_id]
        if not targets:
            return []

        with self.db.connection() as conn:
            cursor = conn.cursor()
            edge_pairs: List[Tuple[str, str]] = []
            for cid in targets:
                edge_pairs.append((user_id, cid))
                edge_pairs.append((cid, user_id))

            cursor.executemany(
                "DELETE FROM contacts WHERE user_id = %s AND contact_id = %s",
                edge_pairs,
            )
            conn.commit()
            cursor.close()
            return targets

    def apply_status_updates(self, status_updates: Dict[str, str]) -> None:
        """Persist a batch of user status changes inside a single transaction."""
        if not status_updates:
            return

        with self.db.connection() as conn:
            cursor = conn.cursor()
            params = [(status, uid) for uid, status in status_updates.items()]
            cursor.executemany("UPDATE users SET status = %s WHERE id = %s", params)
            conn.commit()
            cursor.close()

    def create_alerts(self, sender_id: str, recipient_ids: Iterable[str], message: str) -> List[str]:
        """Insert an alert message row for each recipient."""
        recipients = list(dict.fromkeys(recipient_ids))
        if not recipients:
            return []

        with self.db.connection() as conn:
            cursor = conn.cursor()
            rows = [(rid, sender_id, message) for rid in recipients]
            cursor.executemany(
                "INSERT INTO messages (recipient_id, sender_id, message) VALUES (%s, %s, %s)",
                rows,
            )
            conn.commit()
            cursor.close()
            return recipients

    def get_messages(self, user_id: str) -> List[Dict[str, Any]]:
        """Retrieve alert messages for a user, newest first."""
        with self.db.connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT id, sender_id, message, is_read, created_at "
                "FROM messages WHERE recipient_id = %s "
                "ORDER BY created_at DESC, id DESC",
                (user_id,),
            )
            rows = cursor.fetchall()
            cursor.close()

            for row in rows:
                if row.get("created_at") is not None:
                    row["created_at"] = row["created_at"].isoformat()
                row["is_read"] = bool(row.get("is_read", False))
            return rows
