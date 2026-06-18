"""SQLite database layer for Project T.

Schema: users, workspaces, posts, messages, shorts_jobs, shorts_clips.
Uses raw sqlite3 — no ORM overhead. Structured for future SQLAlchemy migration.

Optimizations:
- Module-level connection cache for connection reuse
- Database indexes on frequently-queried columns
- Slow query logging (>100ms)
"""
from __future__ import annotations

import logging
import time
import sqlite3
from pathlib import Path
from typing import Any

_log = logging.getLogger("project-t.db")

# Connection cache: reuse the same connection per database URL string
_db_cache: dict[str, sqlite3.Connection] = {}


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _slow_query_log(sql: str, duration: float) -> None:
    """Log queries that exceed the 100ms threshold."""
    if duration > 0.1:
        _log.warning("SLOW QUERY (%.0fms): %.200s", duration * 1000, sql.strip())


def _execute_logged(cursor, sql: str, params=None, many: bool = False) -> None:
    """Execute a query with timing for slow-query logging."""
    t0 = time.perf_counter()
    if many:
        cursor.executemany(sql, params or [])
    else:
        cursor.execute(sql, params or [])
    t1 = time.perf_counter()
    _slow_query_log(sql, t1 - t0)


def connect(db_url: str) -> sqlite3.Connection:
    """Connect to SQLite database and ensure schema exists."""
    # Parse sqlite:/// path from connection string
    db_path = db_url.replace("sqlite:///", "")
    ensure_dir(Path(db_path).parent)

    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row

    # WAL mode for concurrent read performance
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    # Cache size: 32 MB
    conn.execute("PRAGMA cache_size=-32768")
    # Synchronous NORMAL for WAL safety + speed
    conn.execute("PRAGMA synchronous=NORMAL")

    # Schema DDL (safe CREATE TABLE IF NOT EXISTS)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            name TEXT NOT NULL,
            role TEXT DEFAULT 'Social manager',
            initials TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS workspaces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            name TEXT NOT NULL DEFAULT 'Acme Studio',
            timezone TEXT NOT NULL DEFAULT 'GMT+7 · Bangkok',
            followers_count INTEGER NOT NULL DEFAULT 48200,
            engagement_rate REAL NOT NULL DEFAULT 6.4,
            social_score INTEGER NOT NULL DEFAULT 87,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id INTEGER NOT NULL REFERENCES workspaces(id),
            caption TEXT NOT NULL DEFAULT '',
            platforms TEXT NOT NULL DEFAULT '[]',
            media_url TEXT,
            status TEXT NOT NULL DEFAULT 'draft',
            scheduled_at TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            published_at TEXT
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT NOT NULL,
            author TEXT NOT NULL,
            kind TEXT NOT NULL,
            snippet TEXT NOT NULL,
            time_label TEXT NOT NULL,
            is_liked INTEGER DEFAULT 0,
            is_archived INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS shorts_jobs (
            id TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            url TEXT,
            status TEXT NOT NULL DEFAULT 'queued',
            progress INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            completed_at TEXT
        );

        CREATE TABLE IF NOT EXISTS shorts_clips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT NOT NULL REFERENCES shorts_jobs(id),
            title TEXT NOT NULL,
            caption TEXT NOT NULL,
            duration TEXT NOT NULL,
            thumbnail_url TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            caption TEXT NOT NULL,
            platforms TEXT NOT NULL DEFAULT '[]',
            category TEXT NOT NULL DEFAULT 'custom',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS media_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            url TEXT NOT NULL,
            size_bytes INTEGER NOT NULL DEFAULT 0,
            content_type TEXT NOT NULL DEFAULT '',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS platform_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workspace_id INTEGER NOT NULL REFERENCES workspaces(id),
            platform TEXT NOT NULL,
            access_token TEXT NOT NULL,
            refresh_token TEXT,
            token_expires_at TEXT,
            scope TEXT,
            page_id TEXT,
            account_name TEXT,
            is_connected INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            UNIQUE(workspace_id, platform)
        );
    """)

    # Schema evolution: add columns that may not exist in older databases
    _migrate_add_column(conn, "workspaces", "followers_count", "INTEGER NOT NULL DEFAULT 48200")
    _migrate_add_column(conn, "workspaces", "engagement_rate", "REAL NOT NULL DEFAULT 6.4")
    _migrate_add_column(conn, "workspaces", "social_score", "INTEGER NOT NULL DEFAULT 87")
    _migrate_add_column(conn, "workspaces", "language", "TEXT NOT NULL DEFAULT 'vi'")

    # Seed default data if tables are empty
    conn.execute("""
        INSERT OR IGNORE INTO users (id, email, password_hash, name, role, initials)
        VALUES (1, 'ava@acme.studio', '$2b$12$YU7PlA2Tg.qsLZ3ZeXHrNOz1zNLIpTj81cWH0vIT77akYA2iVDTzO', 'Ava Lin', 'Social manager', 'AL')
    """)
    conn.execute("""
        INSERT OR IGNORE INTO workspaces (id, user_id, name, timezone, followers_count, engagement_rate, social_score, language)
        VALUES (1, 1, 'Acme Studio', 'GMT+7 · Bangkok', 48200, 6.4, 87, 'vi')
    """)

    # Seed mock messages if empty
    cursor = conn.execute("SELECT COUNT(*) FROM messages")
    if cursor.fetchone()[0] == 0:
        _seed_messages(conn)

    # Seed mock posts if empty
    cursor = conn.execute("SELECT COUNT(*) FROM posts")
    if cursor.fetchone()[0] == 0:
        _seed_posts(conn)

    # Seed templates if empty
    cursor = conn.execute("SELECT COUNT(*) FROM templates")
    if cursor.fetchone()[0] == 0:
        _seed_templates(conn)

    # Create indexes on frequently-queried columns
    _create_indexes(conn)

    conn.commit()
    return conn


def _create_indexes(conn: sqlite3.Connection) -> None:
    """Ensure indexes exist on frequently-queried columns."""
    conn.executescript("""
        CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(status);
        CREATE INDEX IF NOT EXISTS idx_posts_scheduled_at ON posts(scheduled_at);
        CREATE INDEX IF NOT EXISTS idx_posts_workspace_id ON posts(workspace_id);
        CREATE INDEX IF NOT EXISTS idx_messages_platform ON messages(platform);
        CREATE INDEX IF NOT EXISTS idx_messages_is_archived ON messages(is_archived);
        CREATE INDEX IF NOT EXISTS idx_shorts_jobs_status ON shorts_jobs(status);
        CREATE INDEX IF NOT EXISTS idx_templates_category ON templates(category);
    """)


def _migrate_add_column(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
    """Add a column to a table if it does not already exist (schema evolution)."""
    try:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")
    except sqlite3.OperationalError:
        pass  # Column already exists


def _seed_messages(conn: sqlite3.Connection) -> None:
    """Insert initial mock inbox messages."""
    messages = [
        ("instagram", "Minh Trần", "comment", "Yêu cái reel mới 🔥 khi nào ra mắt vậy? Cần cái này lên feed gấp.", "2m"),
        ("x", "@priya.codes", "mention", "Vừa thử workflow bạn đăng — tiết kiệm cả buổi chiều. Đã mention bạn trong thread của mình.", "11m"),
        ("facebook", "Quang Nguyễn", "dm", "Chào bạn! Cho mình xin bảng giá gói team nhé? Sắp tới onboard khoảng 12 người.", "18m"),
        ("youtube", "GrowthByDesign", "comment", "Kênh hay quá. Nhịp edit này chuẩn lắm — bạn cắt bằng phần mềm gì vậy?", "34m"),
        ("tiktok", "@maya.makes", "mention", "Đã duet tutorial của bạn, hy vọng bạn không phiền! Mọi người mê cái transition ở 0:14.", "47m"),
        ("instagram", "Hương Phạm", "dm", "Ý tưởng collab: mình chạy trang bền vững với 40k follow. Muốn cross-post gì đó.", "1h"),
        ("x", "@devon_ux", "comment", "Quan điểm này chuẩn lắm. Đang bookmark cả thread cho buổi design crit.", "1h"),
        ("youtube", "Thảo Lê", "dm", "Ngỏ ý tài trợ — tụi mình muốn góp studio bạn trong Q3 creator spotlight.", "2h"),
        ("facebook", "Linh Vũ", "comment", "Đã share bài này với cả nhóm marketing. Cái slide before/after đáng xem lắm.", "3h"),
        ("tiktok", "@theclipfarm", "comment", "Thuật toán ưu ái cho mình xem cái này lúc 2h sáng — giờ xem 6 lần rồi.", "4h"),
        ("instagram", "Đức Trần", "mention", "Đã tag bạn trong story re-share — có ghi nguồn, cần gỡ thì báo mình nhé.", "5h"),
        ("x", "@samira.builds", "dm", "Hỏi nhanh trước khi đăng ký: lịch có hỗ trợ TikTok carousel chưa, hay chỉ clip đơn?", "6h"),
    ]
    conn.executemany(
        "INSERT INTO messages (platform, author, kind, snippet, time_label) VALUES (?, ?, ?, ?, ?)",
        messages,
    )


def _seed_posts(conn: sqlite3.Connection) -> None:
    """Insert sample posts."""
    import json
    posts = [
        (1, "New product launch announcement for summer collection 🔥", json.dumps(["tiktok", "instagram"]), "published", None),
        (1, "Behind the scenes: our team's creative process", json.dumps(["instagram", "x"]), "scheduled", "2026-06-18T09:00:00"),
        (1, "5 tips for better social media engagement", json.dumps(["tiktok", "instagram", "x"]), "published", None),
        (1, "Customer testimonial: how our platform saved them 20hrs/week", json.dumps(["linkedin", "x"]), "draft", None),
        (1, "Holiday campaign planning guide 🎄", json.dumps(["instagram", "facebook"]), "published", None),
    ]
    conn.executemany(
        "INSERT INTO posts (workspace_id, caption, platforms, status, scheduled_at) VALUES (?, ?, ?, ?, ?)",
        posts,
    )


def _seed_templates(conn: sqlite3.Connection) -> None:
    """Insert pre-built post templates."""
    import json
    templates = [
        ("Product Launch", "Introducing our latest innovation — [product name] 🚀\n\nDesigned to help you [key benefit]. Now available for early access.\n\n#ProductLaunch #Innovation #NewDrop", json.dumps(["tiktok", "instagram", "x"]), "campaign"),
        ("Behind the Scenes", "Behind the scenes at [brand name] HQ 🎬\n\nHere's how we brought [project] to life. The process was intense but worth every second.\n\n#BehindTheScenes #BTS #CreativeProcess", json.dumps(["instagram", "tiktok"]), "engagement"),
        ("Customer Testimonial", "Don't just take our word for it — here's what [customer] had to say about working with us 🌟\n\n\"[Quote about the experience/result]\"\n\n#ClientLove #Testimonial #RealResults", json.dumps(["linkedin", "x", "facebook"]), "social-proof"),
        ("Tip / How-To", "Pro tip 🔑\n\n[One actionable tip]\n\nMost people don't know this, but it can save you hours. Save this for later!\n\n#ProTip #HowTo #Productivity", json.dumps(["tiktok", "instagram", "x"]), "educational"),
        ("Poll / Question", "We want to hear from you! 🗳️\n\nWhich [topic] matters most to you right now?\n\nA) [Option 1]\nB) [Option 2]\nC) [Option 3]\nD) All of the above\n\nDrop your answer in the comments! 👇", json.dumps(["instagram", "x", "facebook"]), "interactive"),
        ("Holiday Greeting", "Wishing you a wonderful [holiday] from all of us at [brand name]! 🎉\n\nThank you for being part of our journey this year. Here's to more amazing moments ahead.\n\n#HappyHolidays #[holiday] #Grateful", json.dumps(["instagram", "facebook", "linkedin"]), "seasonal"),
    ]
    conn.executemany(
        "INSERT INTO templates (name, caption, platforms, category) VALUES (?, ?, ?, ?)",
        templates,
    )


# ---- CRUD Helpers ----

def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row) if row else {}


def rows_to_list(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]


def get_db(db_url: str) -> sqlite3.Connection:
    """Get a database connection with caching for connection reuse.

    Reuses the same connection per database URL string to avoid
    the overhead of opening a new connection on every API call.
    """
    if db_url in _db_cache:
        conn = _db_cache[db_url]
        # Quick connection health check
        try:
            conn.execute("SELECT 1")
            return conn
        except (sqlite3.ProgrammingError, sqlite3.OperationalError):
            # Connection closed — create a new one
            pass
    conn = connect(db_url)
    _db_cache[db_url] = conn
    return conn
