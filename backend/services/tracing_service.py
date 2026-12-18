"""Application service orchestrating MySQL persistence and C++ graph algorithms."""

from typing import Any, Dict, List

from backend.database.repository import ContactTracingRepository
from backend.services.cpp_engine import CppGraphEngine


class TracingService:
    """High-level use cases for user accounts, contacts, infection state, alerts, and graphs."""

    def __init__(
        self,
        repository: ContactTracingRepository,
        cpp_engine: CppGraphEngine,
        max_depth: int = 2,
    ) -> None:
        self.repo = repository
        self.cpp = cpp_engine
        self.max_depth = max_depth

    @staticmethod
    def _clean_id(value: Any) -> str:
        return str(value).strip() if value is not None else ""

    def health_check(self) -> Dict[str, Any]:
        """Check database and C++ engine availability."""
        db_ok = self.repo.ping()
        cpp_ok = self.cpp.exec_path.exists()
        return {
            "status": "ok" if (db_ok and cpp_ok) else "error",
            "database": "connected" if db_ok else "disconnected",
            "cpp_engine": "ready" if cpp_ok else "missing",
        }

    def register_user(self, data: Dict[str, Any]) -> Dict[str, Any]:
        user_id = self._clean_id(data.get("id"))
        name = self._clean_id(data.get("name"))
        location = self._clean_id(data.get("location"))

        if not user_id or not name:
            return {"status": "error", "msg": "User ID and name are required"}

        try:
            age = int(data.get("age"))
        except (TypeError, ValueError):
            return {"status": "error", "msg": "Age must be a valid integer"}

        if age <= 0 or age > 150:
            return {"status": "error", "msg": "Age must be between 1 and 150"}

        if self.repo.get_user(user_id):
            return {"status": "error", "msg": "User already exists"}

        self.repo.create_user(user_id=user_id, name=name, age=age, location=location)
        return {"status": "ok", "id": user_id}

    def login_user(self, data: Dict[str, Any]) -> Dict[str, Any]:
        user_id = self._clean_id(data.get("id"))
        if not user_id:
            return {"status": "error", "msg": "User ID is required"}

        user = self.repo.get_user(user_id)
        if not user:
            return {"status": "error", "msg": "User not found"}

        return {
            "status": "ok",
            "user": {
                "id": user["id"],
                "name": user["name"],
                "age": int(user["age"]),
                "location": user["location"] or "",
                "status": user["status"],
            },
        }

    def add_contacts(self, data: Dict[str, Any]) -> Dict[str, Any]:
        user_id = self._clean_id(data.get("id"))
        raw_contacts = data.get("contacts") or []
        if not user_id:
            return {"status": "error", "msg": "User ID is required"}
        if not isinstance(raw_contacts, list):
            return {"status": "error", "msg": "Contacts must be a list of user IDs"}

        if not self.repo.get_user(user_id):
            return {"status": "error", "msg": "User not found"}

        contact_ids = [self._clean_id(cid) for cid in raw_contacts if self._clean_id(cid)]
        if not contact_ids:
            return {"status": "error", "msg": "Provide at least one contact user ID"}

        added, missing = self.repo.add_contacts(user_id, contact_ids)
        if not added:
            if missing:
                return {
                    "status": "error",
                    "msg": f"Contact user(s) not found: {', '.join(missing)}",
                }
            return {"status": "error", "msg": "No valid contacts to add"}

        # Recompute exposure for the user and newly linked contacts
        users_graph = self.repo.get_all_graph_users()
        cpp_res = self.cpp.run(
            {
                "command": "recompute_exposure",
                "ids": [user_id, *added],
                "users": users_graph,
            }
        )
        if cpp_res.get("status") == "ok":
            self.repo.apply_status_updates(cpp_res.get("status_updates", {}))

        return {"status": "ok", "added": added, "missing": missing}

    def remove_contacts(self, data: Dict[str, Any]) -> Dict[str, Any]:
        user_id = self._clean_id(data.get("id"))
        raw_contacts = data.get("contacts") or []
        if not user_id:
            return {"status": "error", "msg": "User ID is required"}
        if not isinstance(raw_contacts, list):
            return {"status": "error", "msg": "Contacts must be a list of user IDs"}

        if not self.repo.get_user(user_id):
            return {"status": "error", "msg": "User not found"}

        contact_ids = [self._clean_id(cid) for cid in raw_contacts if self._clean_id(cid)]
        removed = self.repo.remove_contacts(user_id, contact_ids)

        if removed:
            users_graph = self.repo.get_all_graph_users()
            cpp_res = self.cpp.run(
                {
                    "command": "recompute_exposure",
                    "ids": [user_id, *removed],
                    "users": users_graph,
                }
            )
            if cpp_res.get("status") == "ok":
                self.repo.apply_status_updates(cpp_res.get("status_updates", {}))

        return {"status": "ok", "removed": removed}

    def mark_infected(self, data: Dict[str, Any]) -> Dict[str, Any]:
        user_id = self._clean_id(data.get("id"))
        if not user_id:
            return {"status": "error", "msg": "User ID is required"}

        users_graph = self.repo.get_all_graph_users()
        cpp_res = self.cpp.run(
            {
                "command": "mark_infected",
                "id": user_id,
                "users": users_graph,
            }
        )
        if cpp_res.get("status") != "ok":
            return cpp_res

        self.repo.apply_status_updates(cpp_res.get("status_updates", {}))
        return {"status": "ok", "user_status": cpp_res.get("user_status", "infected")}

    def unmark_infected(self, data: Dict[str, Any]) -> Dict[str, Any]:
        user_id = self._clean_id(data.get("id"))
        if not user_id:
            return {"status": "error", "msg": "User ID is required"}

        users_graph = self.repo.get_all_graph_users()
        cpp_res = self.cpp.run(
            {
                "command": "unmark_infected",
                "id": user_id,
                "users": users_graph,
            }
        )
        if cpp_res.get("status") != "ok":
            return cpp_res

        self.repo.apply_status_updates(cpp_res.get("status_updates", {}))
        return {"status": "ok", "user_status": cpp_res.get("user_status", "healthy")}

    def send_infection_alert(self, data: Dict[str, Any]) -> Dict[str, Any]:
        user_id = self._clean_id(data.get("id"))
        if not user_id:
            return {"status": "error", "msg": "User ID is required"}

        user = self.repo.get_user(user_id)
        if not user:
            return {"status": "error", "msg": "User not found"}

        contacts = self.repo.get_direct_contacts(user_id)
        alert_msg = (
            f"ALERT: {user['name']} ({user_id}) has been marked as INFECTED. "
            "You have been in direct contact with this person. "
            "Please monitor your health and consider getting tested."
        )
        alerted = self.repo.create_alerts(sender_id=user_id, recipient_ids=contacts, message=alert_msg)
        return {"status": "ok", "alerted": alerted}

    def get_messages(self, data: Dict[str, Any]) -> Dict[str, Any]:
        user_id = self._clean_id(data.get("id"))
        if not user_id:
            return {"status": "error", "msg": "User ID is required"}

        if not self.repo.get_user(user_id):
            return {"status": "error", "msg": "User not found"}

        rows = self.repo.get_messages(user_id)
        return {
            "status": "ok",
            "messages": [row["message"] for row in rows],
            "message_items": rows,
        }

    def get_exposure_graph(self, data: Dict[str, Any]) -> Dict[str, Any]:
        user_id = self._clean_id(data.get("id"))
        if not user_id:
            return {"status": "error", "msg": "User ID is required"}

        max_depth = data.get("max_depth", self.max_depth)
        try:
            max_depth = max(1, min(int(max_depth), 5))
        except (TypeError, ValueError):
            max_depth = self.max_depth

        users_graph = self.repo.get_all_graph_users()
        return self.cpp.run(
            {
                "command": "get_exposure_graph",
                "id": user_id,
                "max_depth": max_depth,
                "users": users_graph,
            }
        )
