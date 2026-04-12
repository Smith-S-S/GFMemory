import sqlite3
from pathlib import Path

SCHEMA_SQL = [
    """
    CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT UNIQUE NOT NULL,
        project TEXT NOT NULL DEFAULT 'memory-girlfriend',
        created_at TEXT NOT NULL,
        created_at_epoch INTEGER NOT NULL,
        status TEXT CHECK(status IN ('active','completed')) NOT NULL DEFAULT 'active'
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS observations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        project TEXT NOT NULL DEFAULT 'memory-girlfriend',
        type TEXT NOT NULL,
        title TEXT, subtitle TEXT, facts TEXT, narrative TEXT,
        concepts TEXT, files_read TEXT, files_modified TEXT,
        content_hash TEXT,
        discovery_tokens INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        created_at_epoch INTEGER NOT NULL,
        FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS session_summaries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT UNIQUE NOT NULL,
        project TEXT NOT NULL DEFAULT 'memory-girlfriend',
        request TEXT, investigated TEXT, learned TEXT,
        completed TEXT, next_steps TEXT, notes TEXT,
        discovery_tokens INTEGER DEFAULT 0,
        created_at TEXT NOT NULL,
        created_at_epoch INTEGER NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_prompts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        prompt_number INTEGER NOT NULL,
        prompt_text TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_at_epoch INTEGER NOT NULL,
        FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
    )
    """,
]


INDEXES_SQL = [
    "CREATE INDEX IF NOT EXISTS idx_obs_session ON observations(session_id)",
    "CREATE INDEX IF NOT EXISTS idx_obs_type ON observations(type)",
    "CREATE INDEX IF NOT EXISTS idx_obs_created ON observations(created_at_epoch DESC)",
    "CREATE INDEX IF NOT EXISTS idx_obs_hash ON observations(content_hash)",
    "CREATE INDEX IF NOT EXISTS idx_prompt_session ON user_prompts(session_id)",
]

def init_sqlite(cfg)-> sqlite3.Connection:
    """Open/create the SQLite DB, run the schema, and return a connection.

    The connection has ``row_factory`` set so rows behave like dicts.
    """

    db_dir = Path(cfg["sql_store_path"])
    db_dir.mkdir(parents=True, exist_ok=True)
    db_path = db_dir / cfg["table_name"]

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA journal_mode = WAL")
    # 🚀 PRAGMA journal_mode = WAL
    # 👉 WAL = Write-Ahead Logging
    # What it does:
    # Allows reading and writing at the same time
    # Improves performance for apps with multiple operations
    
    conn.execute("PRAGMA synchronous = NORMAL")
    # 🚀 PRAGMA synchronous = NORMAL
    # 👉 What it does:
    # Controls how SQLite flushes changes to disk
    # NORMAL = Flush after every commit (good balance)
    # OFF = Fastest (not recommended for production)
    # FULL = Safest (slowest)
    
    conn.execute("PRAGMA foreign_keys = ON")
    # 🚀 PRAGMA foreign_keys = ON
    # 👉 What it does:
    # Enables foreign key constraints
    # Ensures referential integrity between tables
    
    conn.execute("PRAGMA temp_store = memory")
    # 🚀 PRAGMA temp_store = memory
    # 👉 What it does:
    # Stores temporary tables in memory instead of disk
    # Speeds up queries that use temporary tables
    

    # Run schema
    for sql in SCHEMA_SQL:
        conn.execute(sql)
    for sql in INDEXES_SQL:
        conn.execute(sql)
    conn.commit()
    return conn