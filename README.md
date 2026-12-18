# Dynamic Contact Tracing Web App

A full-stack dynamic contact tracing web application that models human interactions as a bidirectional graph to track exposure chains, assess personal risk levels, and dispatch exposure alerts. It pairs an interactive Cytoscape.js frontend with a modular Python (Flask) API, a MySQL relational database, and a stateless C++17 graph computation engine.

---

## 1. Overall Workflow

1. **Register & Sign In** — A user registers with a unique `id`, `name`, `age`, and optional `location` (defaulting to `healthy` status) or logs in with an existing `id`.
2. **Build Contact Network** — Users add or remove contacts by user ID. Each link creates a symmetric bidirectional edge in MySQL and automatically triggers exposure recalculation via the C++ engine.
3. **Report / Revert Infection** —
   - **Mark Infected:** Sets the user's status to `infected`, propagates `exposed` status to direct (`level 1`) contacts (without downgrading contacts who are already `infected`), and dispatches alert notifications stored in MySQL.
   - **Unmark Infected:** Re-evaluates the user (reverting to `healthy`, or `exposed` if they still have an infected contact) and safely reverts direct `exposed` contacts back to `healthy` only if they have no other `infected` neighbors.
4. **Inspect Alerts & Exposure Graph** — The dashboard fetches timestamped alert messages and queries the C++ engine for a Breadth-First Search (BFS) subgraph up to 2 hops (`level 0` self, `level 1` direct contacts, `level 2` secondary contacts), rendering color-coded nodes (`healthy` green, `exposed` yellow, `infected` red) alongside a computed risk badge (`LOW`, `MEDIUM`, `HIGH`).

---

## 2. Architecture & Project Structure

The project separates **HTTP routing**, **business orchestration**, **relational persistence**, and **graph computation** into distinct layers:

```text
+--------------------------+        HTTP / JSON         +----------------------------------+
|   Frontend (Browser)     | <------------------------> |   Flask Routes (Blueprints)      |
|   HTML + TailwindCSS     |                            |   auth_routes & tracing_routes   |
|   Cytoscape.js + api.js  |                            +----------------+-----------------+
+--------------------------+                                             |
                                                                         v
+--------------------------+       JSON stdin/stdout    +----------------------------------+
|   C++17 Graph Engine     | <------------------------> |   TracingService                 |
|   backend/cpp/           |                            |   Validation & orchestration     |
|   BFS, propagation, risk |                            +----------------+-----------------+
+--------------------------+                                             |
                                                                         v
                                                        +----------------------------------+
                                                        |   MySQL Repository & Pool        |
                                                        |   users, contacts, messages      |
                                                        +----------------------------------+
```

### Directory Layout

```text
finalsummerproject/
├── .env.example                 # Template for local environment variables
├── .gitignore                   # Ignores .env, venv/, caches, OS/editor metadata, binaries
├── requirements.txt             # Python dependencies
├── README.md                    # Project documentation
│
├── backend/
│   ├── app.py                   # Flask application factory, static serving, error handlers
│   ├── config.py                # Centralized configuration loaded from .env
│   ├── routes/
│   │   ├── auth_routes.py       # /register, /login
│   │   └── tracing_routes.py    # /health, /addContact, /removeContact, /markInfected, etc.
│   ├── database/
│   │   ├── connection.py        # Pooled MySQL connections & automatic schema bootstrapper
│   │   ├── init_db.py           # Standalone CLI to initialize MySQL database and tables
│   │   └── repository.py        # Parameterized SQL queries for users, contacts, and messages
│   ├── services/
│   │   ├── cpp_engine.py        # Cross-platform C++ binary resolver/compiler & JSON IPC bridge
│   │   └── tracing_service.py   # Business logic connecting MySQL repository and C++ engine
│   └── cpp/
│       ├── graph_logic.cpp      # Pure stateless C++17 graph algorithms
│       └── json.hpp             # nlohmann/json header-only library
│
├── database/
│   ├── schema.sql               # Standalone MySQL DDL script
│   ├── sample_data.json         # Sample graph dataset for seeding
│   └── seed_from_json.py        # Idempotent script to populate MySQL with sample data
│
└── frontend/
    ├── index.html               # Login & Registration UI
    ├── dashboard.html           # Dashboard UI (profile, risk badge, toggle, alerts, graph)
    ├── css/style.css            # Custom styling
    └── js/
        ├── api.js               # Auto-resolved API base URL, fetch wrapper, HTML escaping
        └── graph.js             # Dashboard state management & Cytoscape.js graph rendering
```

---

## 3. Tech & Tools Used

| Layer | Technology / Tool | Purpose |
| :--- | :--- | :--- |
| **Frontend UI** | HTML5, TailwindCSS (CDN), Vanilla JS | Responsive login/registration and dashboard controls without a heavy build step. |
| **Graph Visualization** | Cytoscape.js (`3.26.0`) | Interactive force-directed (`cose`) rendering of 2-hop exposure networks. |
| **Web API** | Python 3, Flask (`3.1.3`), `flask-cors` | REST API endpoints, request validation, static frontend hosting, and CORS support. |
| **Graph Engine** | C++17 (`g++`), `nlohmann/json` | Fast, stateless graph traversal (BFS) and exposure state propagation over JSON IPC. |
| **Database** | MySQL 8+, `mysql-connector-python` | Normalized ACID storage (`users`, `contacts`, `messages`) with connection pooling. |
| **Configuration** | `python-dotenv`, `.env` | Clean separation of database credentials, server ports, and runtime options. |

---

## 4. Implementation Details

### MySQL Relational Schema (`database/schema.sql`)
- **`users`**: Stores `id` (PK), `name`, `age`, `location`, `status` (`ENUM('healthy', 'exposed', 'infected')`), `created_at`, and `updated_at`.
- **`contacts`**: Models undirected contact edges as symmetric pairs `(user_id, contact_id)` with composite PK `(user_id, contact_id)`, secondary index on `contact_id`, and `ON DELETE CASCADE` foreign keys to `users(id)`.
- **`messages`**: Stores exposure alerts with `id` (auto-increment PK), `recipient_id` (FK -> `users.id`), `sender_id` (FK -> `users.id`, `ON DELETE SET NULL`), `message`, `is_read`, and `created_at` indexed by `(recipient_id, created_at DESC)`.

### API Endpoints
All mutation and query endpoints accept `application/json` `POST` payloads and return `{"status": "ok", ...}` or `{"status": "error", "msg": "..."}`:

| Endpoint | Method | Purpose |
| :--- | :--- | :--- |
| `/health` | `GET` | Reports MySQL connection and C++ binary readiness (`200` or `503`). |
| `/register` | `POST` | Validates fields and creates a new `healthy` user. |
| `/login` | `POST` | Authenticates an existing user ID and returns profile metadata. |
| `/addContact` | `POST` | Adds bidirectional edges for existing contact IDs and recomputes exposure. |
| `/removeContact` | `POST` | Removes bidirectional edges and recomputes exposure for affected nodes. |
| `/markInfected` | `POST` | Marks user `infected`, exposes non-infected direct contacts, persists diff. |
| `/unmarkInfected` | `POST` | Reverts user and safely reverts direct `exposed` contacts lacking other infected links. |
| `/sendInfectionAlert` | `POST` | Persists alert messages in MySQL for all direct contacts of the user. |
| `/getMessages` | `POST` | Fetches alert messages for a user ordered newest-first. |
| `/getExposureGraph` | `POST` | Runs BFS (`max_depth=2`) in C++ and returns the subgraph + `risk_summary`. |

### C++ Graph Engine (`backend/cpp/graph_logic.cpp`)
Instead of reading or writing local JSON files, `graph_logic.cpp` operates as a **pure stateless graph processor**:
- **Input (`stdin`):** JSON containing `command`, target `id`, optional `max_depth`/`ids`, and the current graph snapshot (`users` adjacency map loaded from MySQL by Python).
- **Algorithms:**
  - `get_exposure_graph`: Performs BFS with a `visited` set and depth tracking up to `max_depth`, counting direct (`level 1`) and secondary (`level 2`) infected/exposed neighbors to classify `risk_level` (`low`, `medium`, `high`).
  - `mark_infected`: Computes minimal `status_updates` diff without overwriting neighbors that are already `infected`.
  - `unmark_infected` & `recompute_exposure`: Checks every affected node's adjacency list for remaining `infected` neighbors before reverting `exposed` back to `healthy`.
- **Output (`stdout`):** JSON result and `status_updates` map, which `TracingService` commits atomically to MySQL via `apply_status_updates()`.

---

## 5. Setup & Running Locally

### Prerequisites
- **Python 3.10+**
- **C++17 compiler (`g++`)**
- **MySQL Server 8.0+** (running locally or accessible over TCP)

### 1. Create Virtual Environment & Install Dependencies
```bash
python3 -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and set your MySQL credentials:
```bash
cp .env.example .env
```
Key variables in `.env`:
```env
FLASK_HOST=0.0.0.0
FLASK_PORT=5001
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=contact_tracing
```

### 3. Initialize & Seed MySQL (Optional Sample Data)
The Flask app automatically runs `CREATE DATABASE IF NOT EXISTS` and `CREATE TABLE IF NOT EXISTS` on startup. You can also initialize and seed the sample graph manually:
```bash
python backend/database/init_db.py
python database/seed_from_json.py
```

### 4. Start the Application
```bash
python backend/app.py
```
- Open **`http://127.0.0.1:5001/`** in your browser (served directly by Flask), or open `frontend/index.html` with a local static server.
- Check backend + DB + C++ health at **`GET http://127.0.0.1:5001/health`**.

---

From next onwards just start mysql server, activate venv and start the Application. 