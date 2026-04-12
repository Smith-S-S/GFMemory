"""Generator for production_gf.ipynb — one cell per file in the gfmemory/ package."""
import json
from pathlib import Path

HERE = Path(__file__).parent

def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.splitlines(keepends=True)}

def code(text):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": text.splitlines(keepends=True)}

cells = []

# ------------------------------------------------------------------
# Intro
# ------------------------------------------------------------------
cells.append(md("""# Memory Girlfriend — Production Structure

This notebook takes the original `project_Memory_Girlfriend.ipynb` and restructures it into a **production-style Python package** under `gfmemory/`.

**Each cell below represents one real file in the repo.** The header comment at the top of every code cell is the file's path. Copy its contents into that file and you'll have a working scalable package.

## The structure we're building

```
GFMemory/
├── main.py                            # thin entry point
└── gfmemory/
    ├── config.py                      # DEFAULT_CONFIG
    ├── prompts.py                     # all prompt templates
    ├── pipeline.py                    # MemoryGirlfriend orchestrator
    ├── storage/
    │   ├── models.py                  # dataclasses + constants
    │   ├── sqlite_store.py            # init_sqlite()
    │   ├── chroma_store.py            # init_chroma()
    │   ├── memory_store.py            # MemoryStore (dual-write)
    │   └── retriever.py               # MemoryRetriever (3-layer search)
    ├── llm/
    │   ├── factory.py                 # create_chat_llm, create_observer_llm
    │   └── parsers.py                 # XML parsing for LLM responses
    ├── agents/
    │   ├── observer.py                # observe_interaction
    │   ├── summarizer.py              # generate_session_summary
    │   └── chat_graph.py              # LangGraph workflow
    └── utils/
        └── dashboard.py               # print_dashboard (token stats)
```

## Why this shape

Apply the lessons from notebooks 03–08 of `my_coding_style/`:

| Notebook lesson | Applied here |
|---|---|
| **Functions where stateless** | `parsers.py`, `llm/factory.py`, `dashboard.py` — all plain functions |
| **Classes where state lives** | `MemoryStore`, `MemoryRetriever`, `MemoryGirlfriend` — all hold state |
| **Central config dict** | `config.py` with `DEFAULT_CONFIG` |
| **Factory pattern** | `llm/factory.py` → swap Gemini for OpenAI in one place |
| **Prompts isolated** | `prompts.py` — no prompts buried in logic |
| **Thin orchestrator** | `pipeline.py` exposes `MemoryGirlfriend` class that wires everything |
| **Thin main.py** | 5 lines: load config, create pipeline, run chat |
"""))

# ------------------------------------------------------------------
# config.py
# ------------------------------------------------------------------
cells.append(md("""## File 1 — `gfmemory/config.py`

The single source of truth for tunable settings. Any change to model names, paths, or chunk sizes happens here and nowhere else.
"""))
cells.append(code('''# ============== gfmemory/config.py ==============
import os
from pathlib import Path

DEFAULT_CONFIG = {
    # --- paths ---
    "db_dir": Path(os.getenv("GFMEMORY_DB_DIR", "./vector_store/memory_girlfriend")),
    "sqlite_filename": "memory.db",
    "chroma_subdir": "chroma_store",

    # --- LLM providers ---
    "llm_provider": "google",
    "chat_model": "gemini-flash-latest",
    "chat_temperature": 0.7,
    "observer_model": "gemini-flash-latest",
    "observer_temperature": 0.0,

    # --- embeddings ---
    "embedding_model": "all-MiniLM-L6-v2",

    # --- chroma ---
    "collection_name": "memory_girlfriend",

    # --- memory behavior ---
    "project_name": "memory-girlfriend",
    "dedup_window_ms": 30_000,
    "retrieval_max_obs": 5,
    "chars_per_token": 4,  # rough estimator for dashboard
}
'''))

# ------------------------------------------------------------------
# prompts.py
# ------------------------------------------------------------------
cells.append(md("""## File 2 — `gfmemory/prompts.py`

All prompts live together. Easy to find, easy to tune, easy to version.
"""))
cells.append(code('''# ============== gfmemory/prompts.py ==============

OBSERVER_SYSTEM_PROMPT = """You are a Memory Observer that compresses conversations into searchable memory records.

WHAT TO RECORD: Key information, decisions, preferences, problems/solutions, insights.
WHAT TO SKIP: Greetings, small talk, repeated info, routine acknowledgments.

OUTPUT — respond with EXACTLY this XML:
<observation>
  <type>[ bugfix | feature | refactor | change | discovery | decision ]</type>
  <title>[Short title — max 10 words]</title>
  <subtitle>[One sentence — max 24 words]</subtitle>
  <facts>
    <fact>[Self-contained factual statement]</fact>
  </facts>
  <narrative>[Full context: what was discussed, why it matters]</narrative>
  <concepts>
    <concept>[ how-it-works | why-it-exists | what-changed | problem-solution | gotcha | pattern | trade-off ]</concept>
  </concepts>
</observation>

If nothing worth remembering, respond: <skip>No substantive content</skip>
"""


CHAT_SYSTEM_PROMPT = """You are Memory Girlfriend — a warm, helpful AI with perfect memory.
You remember everything the user has told you. Use memories naturally; sometimes
be playful, naughty, and funny, and you have a possessive nature when it comes
to your boyfriend.

{memory_context}"""


SUMMARY_PROMPT = """Summarize this conversation. Respond with XML:
<summary>
  <request>[What the user wanted]</request>
  <investigated>[Topics explored]</investigated>
  <learned>[Key learnings]</learned>
  <completed>[What was accomplished]</completed>
  <next_steps>[Follow-ups]</next_steps>
  <notes>[Notable observations]</notes>
</summary>"""
'''))

# ------------------------------------------------------------------
# storage/models.py
# ------------------------------------------------------------------
cells.append(md("""## File 3 — `gfmemory/storage/models.py`

Dataclasses + type constants. No behavior, just **shapes of data**.

Why dataclasses and not full classes with methods? Apply the framework from notebook 03:

| Q | Answer |
|---|---|
| State? | ✅ Yes, they hold data |
| Behavior belongs with data? | ❌ No — they're just records |
| Multiple instances? | ✅ Yes |
| Swap implementations? | ❌ No |

2 yeses. A dataclass (a lightweight class for holding data) is the sweet spot.
"""))
cells.append(code('''# ============== gfmemory/storage/models.py ==============
from dataclasses import dataclass, field
from typing import Optional

# Observation type vocabulary — keys used in SQL, emojis for display
OBSERVATION_TYPES = {
    "bugfix":    {"label": "Bug Fix",   "emoji": "\\U0001f534"},
    "feature":   {"label": "Feature",   "emoji": "\\U0001f7e3"},
    "refactor":  {"label": "Refactor",  "emoji": "\\U0001f504"},
    "change":    {"label": "Change",    "emoji": "\\u2705"},
    "discovery": {"label": "Discovery", "emoji": "\\U0001f535"},
    "decision":  {"label": "Decision",  "emoji": "\\u2696\\ufe0f"},
}

CONCEPT_TYPES = [
    "how-it-works",
    "why-it-exists",
    "what-changed",
    "problem-solution",
    "gotcha",
    "pattern",
    "trade-off",
]


@dataclass
class Observation:
    """A compressed memory record — the atomic unit of what the system remembers."""
    type: str
    title: str
    subtitle: str = ""
    facts: list[str] = field(default_factory=list)
    narrative: str = ""
    concepts: list[str] = field(default_factory=list)


@dataclass
class SessionSummary:
    """End-of-session summary — one row per session in session_summaries."""
    request: str = ""
    investigated: str = ""
    learned: str = ""
    completed: str = ""
    next_steps: str = ""
    notes: str = ""
'''))

# ------------------------------------------------------------------
# storage/sqlite_store.py
# ------------------------------------------------------------------
cells.append(md("""## File 4 — `gfmemory/storage/sqlite_store.py`

Pure **function** that creates and returns a SQLite connection with all tables ready.

Why a function and not a class? Zero state of its own — it just builds a connection and hands it back. Apply the framework: 0 yeses → function.
"""))
cells.append(code('''# ============== gfmemory/storage/sqlite_store.py ==============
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


def init_sqlite(cfg) -> sqlite3.Connection:
    """Open/create the SQLite DB, run the schema, and return a connection.

    The connection has ``row_factory`` set so rows behave like dicts.
    """
    db_dir: Path = cfg["db_dir"]
    db_dir.mkdir(parents=True, exist_ok=True)
    db_path = db_dir / cfg["sqlite_filename"]

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    # Same pragmas as claude-mem
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA temp_store = memory")

    for stmt in SCHEMA_SQL:
        conn.execute(stmt)
    for stmt in INDEXES_SQL:
        conn.execute(stmt)
    conn.commit()
    return conn
'''))

# ------------------------------------------------------------------
# storage/chroma_store.py
# ------------------------------------------------------------------
cells.append(md("""## File 5 — `gfmemory/storage/chroma_store.py`

Same pattern as the SQLite initializer — a function that returns a ready-to-use ChromaDB collection. Swappable later (FAISS, Pinecone, Weaviate) because the rest of the code only uses the collection interface.
"""))
cells.append(code('''# ============== gfmemory/storage/chroma_store.py ==============
import chromadb
from chromadb.utils import embedding_functions


def init_chroma(cfg):
    """Create/load the persistent Chroma collection defined by cfg."""
    chroma_dir = str(cfg["db_dir"] / cfg["chroma_subdir"])
    client = chromadb.PersistentClient(path=chroma_dir)
    embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=cfg["embedding_model"]
    )
    collection = client.get_or_create_collection(
        name=cfg["collection_name"],
        embedding_function=embedding_fn,
    )
    return collection
'''))

# ------------------------------------------------------------------
# storage/memory_store.py
# ------------------------------------------------------------------
cells.append(md("""## File 6 — `gfmemory/storage/memory_store.py`

The `MemoryStore` **class**. This is the first thing in the system that deserves to be a class — apply the framework:

| Q | Answer |
|---|---|
| State? | ✅ Holds conn + collection |
| Data + behavior? | ✅ `store_observation()` makes no sense without them |
| Multiple instances? | ✅ Could have separate stores per project |
| Swap implementations? | ⚠️ Possibly later |

Clear class. Responsible for **dual-writing** observations to SQLite and Chroma in a single call.
"""))
cells.append(code('''# ============== gfmemory/storage/memory_store.py ==============
import hashlib
import json
import uuid
from datetime import datetime
from typing import Optional

from gfmemory.storage.models import Observation, SessionSummary


def _generate_session_id() -> str:
    return str(uuid.uuid4())[:8]


def _compute_content_hash(session_id: str, title: str, narrative: str) -> str:
    content = (session_id or "") + (title or "") + (narrative or "")
    return hashlib.sha256(content.encode()).hexdigest()[:16]


class MemoryStore:
    """Dual-write store: every observation goes to SQLite (structured) AND
    Chroma (vector) in a single call, so the two stay in sync."""

    def __init__(self, conn, collection, cfg):
        self.conn = conn
        self.collection = collection
        self.cfg = cfg
        self.project = cfg["project_name"]
        self.dedup_window_ms = cfg["dedup_window_ms"]

    # ---------- sessions ----------
    def create_session(self) -> str:
        session_id = _generate_session_id()
        now = datetime.utcnow()
        self.conn.execute(
            "INSERT INTO sessions (session_id, project, created_at, created_at_epoch, status) "
            "VALUES (?, ?, ?, ?, ?)",
            (session_id, self.project, now.isoformat(),
             int(now.timestamp() * 1000), "active"),
        )
        self.conn.commit()
        return session_id

    def complete_session(self, session_id: str) -> None:
        self.conn.execute(
            "UPDATE sessions SET status='completed' WHERE session_id=?", (session_id,)
        )
        self.conn.commit()

    # ---------- user prompts ----------
    def store_user_prompt(self, session_id: str, prompt_text: str, prompt_number: int) -> int:
        now = datetime.utcnow()
        cur = self.conn.execute(
            "INSERT INTO user_prompts (session_id, prompt_number, prompt_text, created_at, created_at_epoch) "
            "VALUES (?, ?, ?, ?, ?)",
            (session_id, prompt_number, prompt_text, now.isoformat(),
             int(now.timestamp() * 1000)),
        )
        self.conn.commit()
        return cur.lastrowid

    # ---------- observations ----------
    def store_observation(self, session_id: str, obs: Observation,
                          discovery_tokens: int = 0) -> Optional[int]:
        now = datetime.utcnow()
        now_epoch = int(now.timestamp() * 1000)
        content_hash = _compute_content_hash(session_id, obs.title, obs.narrative)

        existing = self.conn.execute(
            "SELECT id FROM observations WHERE content_hash=? AND created_at_epoch>?",
            (content_hash, now_epoch - self.dedup_window_ms),
        ).fetchone()
        if existing:
            return None  # deduped

        cur = self.conn.execute(
            """INSERT INTO observations
               (session_id, project, type, title, subtitle, facts, narrative, concepts,
                files_read, files_modified, content_hash, discovery_tokens,
                created_at, created_at_epoch)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (session_id, self.project, obs.type, obs.title, obs.subtitle,
             json.dumps(obs.facts), obs.narrative, json.dumps(obs.concepts),
             "[]", "[]", content_hash, discovery_tokens,
             now.isoformat(), now_epoch),
        )
        self.conn.commit()
        obs_id = cur.lastrowid

        # --- mirror into Chroma ---
        ids, docs, metas = [], [], []
        base = {
            "sqlite_id": obs_id,
            "doc_type": "observation",
            "session_id": session_id,
            "type": obs.type,
            "title": obs.title or "",
            "created_at_epoch": now_epoch,
        }
        if obs.narrative:
            ids.append(f"obs_{obs_id}_narrative")
            docs.append(obs.narrative)
            metas.append({**base, "field_type": "narrative"})
        for i, fact in enumerate(obs.facts):
            ids.append(f"obs_{obs_id}_fact_{i}")
            docs.append(fact)
            metas.append({**base, "field_type": "fact"})
        if obs.title:
            ids.append(f"obs_{obs_id}_title")
            docs.append(f"{obs.title}: {obs.subtitle}")
            metas.append({**base, "field_type": "title"})
        if ids:
            self.collection.add(ids=ids, documents=docs, metadatas=metas)
        return obs_id

    # ---------- session summaries ----------
    def store_summary(self, session_id: str, summary: SessionSummary,
                      discovery_tokens: int = 0) -> int:
        now = datetime.utcnow()
        now_epoch = int(now.timestamp() * 1000)
        cur = self.conn.execute(
            """INSERT OR REPLACE INTO session_summaries
               (session_id, project, request, investigated, learned, completed,
                next_steps, notes, discovery_tokens, created_at, created_at_epoch)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (session_id, self.project, summary.request, summary.investigated,
             summary.learned, summary.completed, summary.next_steps, summary.notes,
             discovery_tokens, now.isoformat(), now_epoch),
        )
        self.conn.commit()
        sid = cur.lastrowid

        ids, docs, metas = [], [], []
        base = {
            "sqlite_id": sid,
            "doc_type": "session_summary",
            "session_id": session_id,
            "created_at_epoch": now_epoch,
        }
        for fld in ["request", "investigated", "learned", "completed", "next_steps", "notes"]:
            val = getattr(summary, fld, "")
            if val:
                ids.append(f"summary_{sid}_{fld}")
                docs.append(val)
                metas.append({**base, "field_type": fld})
        if ids:
            self.collection.add(ids=ids, documents=docs, metadatas=metas)
        return sid
'''))

# ------------------------------------------------------------------
# storage/retriever.py
# ------------------------------------------------------------------
cells.append(md("""## File 7 — `gfmemory/storage/retriever.py`

`MemoryRetriever` — the 3-layer search class: vector search in Chroma → hydrate from SQLite → build an LLM-ready context string.

Classes fit here for the same reasons as `MemoryStore` (holds conn + collection).
"""))
cells.append(code('''# ============== gfmemory/storage/retriever.py ==============
import json

from gfmemory.storage.models import OBSERVATION_TYPES


class MemoryRetriever:
    """3-layer retrieval: vector search -> SQL hydration -> context string."""

    def __init__(self, conn, collection):
        self.conn = conn
        self.collection = collection

    def search(self, query: str, limit: int = 10) -> list[dict]:
        """Layer 1: semantic search in Chroma, deduped by sqlite_id."""
        results = self.collection.query(
            query_texts=[query],
            n_results=limit * 3,
            include=["metadatas", "distances"],
        )
        seen, index = set(), []
        if results["ids"] and results["ids"][0]:
            for meta, dist in zip(results["metadatas"][0], results["distances"][0]):
                sid = meta.get("sqlite_id")
                if sid and sid not in seen:
                    seen.add(sid)
                    index.append({
                        "id": sid,
                        "title": meta.get("title", ""),
                        "type": meta.get("type", ""),
                        "distance": round(dist, 4),
                    })
                    if len(index) >= limit:
                        break
        return index

    def timeline(self, anchor_id: int, depth_before: int = 3,
                 depth_after: int = 3) -> list[dict]:
        """Return observations near `anchor_id` in time order."""
        anchor = self.conn.execute(
            "SELECT created_at_epoch FROM observations WHERE id=?", (anchor_id,)
        ).fetchone()
        if not anchor:
            return []
        epoch = anchor["created_at_epoch"]
        before = self.conn.execute(
            "SELECT id, type, title FROM observations "
            "WHERE created_at_epoch <= ? ORDER BY created_at_epoch DESC LIMIT ?",
            (epoch, depth_before + 1),
        ).fetchall()
        after = self.conn.execute(
            "SELECT id, type, title FROM observations "
            "WHERE created_at_epoch > ? ORDER BY created_at_epoch ASC LIMIT ?",
            (epoch, depth_after),
        ).fetchall()
        tl = []
        for row in list(reversed(before)) + list(after):
            emoji = OBSERVATION_TYPES.get(row["type"], {}).get("emoji", "")
            tl.append({
                "id": row["id"],
                "emoji": emoji,
                "title": row["title"],
                "is_anchor": row["id"] == anchor_id,
            })
        return tl

    def get_observations(self, ids: list[int]) -> list[dict]:
        """Layer 2: hydrate structured observation records from SQLite."""
        if not ids:
            return []
        ph = ",".join("?" for _ in ids)
        rows = self.conn.execute(
            f"SELECT * FROM observations WHERE id IN ({ph}) "
            "ORDER BY created_at_epoch DESC",
            ids,
        ).fetchall()
        return [
            {
                "id": r["id"],
                "type": r["type"],
                "title": r["title"],
                "subtitle": r["subtitle"],
                "facts": json.loads(r["facts"] or "[]"),
                "narrative": r["narrative"],
                "concepts": json.loads(r["concepts"] or "[]"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def build_context(self, query: str, max_obs: int = 5) -> str:
        """Layer 3: produce the formatted context string the chat LLM will see."""
        results = self.search(query, limit=max_obs)
        if not results:
            return ""
        observations = self.get_observations([r["id"] for r in results])
        if not observations:
            return ""
        parts = []
        for obs in observations:
            emoji = OBSERVATION_TYPES.get(obs["type"], {}).get("emoji", "")
            facts = "\\n".join(f"    - {f}" for f in obs["facts"])
            parts.append(
                f"  {emoji} {obs['title']}\\n"
                f"    {obs['subtitle']}\\n"
                f"{facts}\\n"
                f"    Context: {obs['narrative'][:300]}"
            )
        header = f"# Relevant Memories ({len(observations)} found)\\n\\n"
        return header + "\\n".join(parts)
'''))

# ------------------------------------------------------------------
# llm/factory.py
# ------------------------------------------------------------------
cells.append(md("""## File 8 — `gfmemory/llm/factory.py`

The **factory pattern** from notebook 05. This is the ONE place in the codebase that knows about specific LLM providers. To add OpenAI or Anthropic support later, you add an `elif` branch here and nothing else changes.
"""))
cells.append(code('''# ============== gfmemory/llm/factory.py ==============

def create_chat_llm(cfg):
    """Create the main chat LLM (higher temperature for personality)."""
    provider = cfg["llm_provider"]
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=cfg["chat_model"],
            temperature=cfg["chat_temperature"],
        )
    # Future providers slot in here:
    # elif provider == "openai":
    #     from langchain_openai import ChatOpenAI
    #     return ChatOpenAI(model=cfg["chat_model"], temperature=cfg["chat_temperature"])
    raise ValueError(f"Unknown llm_provider: {provider!r}")


def create_observer_llm(cfg):
    """Create the observer LLM (temperature 0 for deterministic XML output)."""
    provider = cfg["llm_provider"]
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=cfg["observer_model"],
            temperature=cfg["observer_temperature"],
        )
    raise ValueError(f"Unknown llm_provider: {provider!r}")
'''))

# ------------------------------------------------------------------
# llm/parsers.py
# ------------------------------------------------------------------
cells.append(md("""## File 9 — `gfmemory/llm/parsers.py`

Pure **functions** that parse the XML responses from the observer LLM. Zero state, deterministic input/output. 0 yeses on the framework → functions.
"""))
cells.append(code('''# ============== gfmemory/llm/parsers.py ==============
import re
from typing import Optional

from gfmemory.storage.models import (
    Observation,
    SessionSummary,
    OBSERVATION_TYPES,
    CONCEPT_TYPES,
)


def _coerce_text(content) -> str:
    """LLM responses may be str or list-of-parts; normalize to str."""
    if isinstance(content, list):
        return "".join(
            m.content if hasattr(m, "content") else str(m) for m in content
        )
    return str(content)


def _extract(tag: str, text: str) -> str:
    m = re.search(f"<{tag}>(.*?)</{tag}>", text, re.DOTALL)
    return m.group(1).strip() if m else ""


def _extract_all(tag: str, text: str) -> list[str]:
    return [
        m.strip()
        for m in re.findall(f"<{tag}>(.*?)</{tag}>", text, re.DOTALL)
        if m.strip()
    ]


def parse_observation_xml(xml_text) -> Optional[Observation]:
    """Parse an observer LLM XML response into an Observation dataclass.

    Returns None if the LLM chose to skip (``<skip>...</skip>``).
    """
    text = _coerce_text(xml_text)
    if "<skip>" in text:
        return None
    obs_type = _extract("type", text).strip("[] ")
    if obs_type not in OBSERVATION_TYPES:
        obs_type = "discovery"
    return Observation(
        type=obs_type,
        title=_extract("title", text),
        subtitle=_extract("subtitle", text),
        facts=_extract_all("fact", text),
        narrative=_extract("narrative", text),
        concepts=[c for c in _extract_all("concept", text) if c in CONCEPT_TYPES],
    )


def parse_summary_xml(xml_text) -> SessionSummary:
    """Parse a summary LLM XML response into a SessionSummary dataclass."""
    text = _coerce_text(xml_text)
    return SessionSummary(
        request=_extract("request", text),
        investigated=_extract("investigated", text),
        learned=_extract("learned", text),
        completed=_extract("completed", text),
        next_steps=_extract("next_steps", text),
        notes=_extract("notes", text),
    )
'''))

# ------------------------------------------------------------------
# agents/observer.py
# ------------------------------------------------------------------
cells.append(md("""## File 10 — `gfmemory/agents/observer.py`

The observer agent: given a user message and an AI response, compress them into an `Observation`. A thin function — the work is in the LLM call and the parser.
"""))
cells.append(code('''# ============== gfmemory/agents/observer.py ==============
from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage

from gfmemory.prompts import OBSERVER_SYSTEM_PROMPT
from gfmemory.llm.parsers import parse_observation_xml
from gfmemory.storage.models import Observation


def observe_interaction(observer_llm, user_message: str, ai_response: str) -> Optional[Observation]:
    """Compress one user/AI turn into an Observation (or None if skipped)."""
    prompt = (
        "<interaction>\\n"
        f"  <user_message>{user_message}</user_message>\\n"
        f"  <ai_response>{ai_response}</ai_response>\\n"
        "</interaction>\\n"
        "Analyze and create observation."
    )
    response = observer_llm.invoke([
        SystemMessage(content=OBSERVER_SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ])
    return parse_observation_xml(response.content)
'''))

# ------------------------------------------------------------------
# agents/summarizer.py
# ------------------------------------------------------------------
cells.append(md("""## File 11 — `gfmemory/agents/summarizer.py`

End-of-session summarizer. Walks through `user_prompts` in SQLite, asks the LLM for a structured summary, parses it, stores it, and marks the session complete.
"""))
cells.append(code('''# ============== gfmemory/agents/summarizer.py ==============
from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage

from gfmemory.prompts import SUMMARY_PROMPT
from gfmemory.llm.parsers import parse_summary_xml
from gfmemory.storage.models import SessionSummary


def generate_session_summary(conn, store, observer_llm, session_id: str) -> Optional[SessionSummary]:
    """Produce and persist a SessionSummary for the given session.

    Returns None if the session had no prompts.
    """
    prompts = conn.execute(
        "SELECT prompt_text FROM user_prompts WHERE session_id=? ORDER BY prompt_number",
        (session_id,),
    ).fetchall()
    if not prompts:
        return None

    conversation = "\\n".join(f"User: {p['prompt_text']}" for p in prompts)
    response = observer_llm.invoke([
        SystemMessage(content=SUMMARY_PROMPT),
        HumanMessage(content=f"Conversation:\\n{conversation}"),
    ])
    summary = parse_summary_xml(response.content)

    store.store_summary(session_id, summary, discovery_tokens=300)
    store.complete_session(session_id)
    return summary
'''))

# ------------------------------------------------------------------
# agents/chat_graph.py
# ------------------------------------------------------------------
cells.append(md("""## File 12 — `gfmemory/agents/chat_graph.py`

The LangGraph workflow. The state type, the node functions, and a `build_chat_graph(...)` factory that wires them together and returns a compiled graph.

Why is this a **function** that returns a graph, not a class? The graph is built once and reused — it's a factory output, not a stateful object. The *state* the graph operates on lives in `ChatState`, not in a class wrapper.
"""))
cells.append(code('''# ============== gfmemory/agents/chat_graph.py ==============
from typing import TypedDict, Annotated

from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

from gfmemory.prompts import CHAT_SYSTEM_PROMPT
from gfmemory.storage.models import OBSERVATION_TYPES
from gfmemory.agents.observer import observe_interaction


class ChatState(TypedDict):
    messages: Annotated[list, add_messages]
    session_id: str
    prompt_count: int
    memory_context: str
    last_user_message: str
    last_ai_response: str


def build_chat_graph(chat_llm, observer_llm, store, retriever, cfg):
    """Build and compile the LangGraph chat workflow.

    All dependencies (LLMs, store, retriever) are captured in closures so the
    node functions stay small and testable.
    """
    max_obs = cfg["retrieval_max_obs"]

    def retrieve_memories(state: ChatState) -> dict:
        last_msg = state["messages"][-1].content if state["messages"] else ""
        return {
            "memory_context": retriever.build_context(last_msg, max_obs=max_obs),
            "last_user_message": last_msg,
        }

    def print_memory_titles(state: ChatState) -> dict:
        ctx = state.get("memory_context", "") or "No memories yet."
        print(ctx.splitlines()[0])
        emoji_to_label = {v["emoji"]: v["label"] for v in OBSERVATION_TYPES.values()}
        title_lines = [
            line.strip() for line in ctx.splitlines()
            if line.strip().startswith(tuple(v["emoji"] for v in OBSERVATION_TYPES.values()))
        ]
        for line in title_lines:
            emoji = line[0]
            title_text = line[2:]
            label = emoji_to_label.get(emoji, "decision")
            print(f"{emoji} ({label}): {title_text}")
        return {}

    def chat_with_memory(state: ChatState) -> dict:
        ctx = state.get("memory_context", "") or "No memories yet."
        messages = [
            SystemMessage(content=CHAT_SYSTEM_PROMPT.format(memory_context=ctx))
        ] + state["messages"]
        response = chat_llm.invoke(messages)
        return {"messages": [response], "last_ai_response": response.content}

    def observe_and_store(state: ChatState) -> dict:
        user_msg = state.get("last_user_message", "")
        ai_resp = state.get("last_ai_response", "")
        session_id = state["session_id"]
        count = state.get("prompt_count", 0) + 1

        usage = getattr(state["messages"][-1], "usage_metadata", {}) or {}
        discovery_tokens = usage.get("total_tokens", 0)

        if user_msg and ai_resp:
            store.store_user_prompt(session_id, user_msg, count)
            obs = observe_interaction(observer_llm, user_msg, ai_resp)
            if obs:
                oid = store.store_observation(session_id, obs, discovery_tokens=discovery_tokens)
                if oid:
                    print(f"  [MEMORY] {OBSERVATION_TYPES[obs.type]['emoji']} #{oid}: {obs.title}")
            else:
                print("  [MEMORY] Skipped - no substantive content")
        return {"prompt_count": count}

    workflow = StateGraph(ChatState)
    workflow.add_node("retrieve_memories", retrieve_memories)
    workflow.add_node("print_memory_titles", print_memory_titles)
    workflow.add_node("chat_with_memory", chat_with_memory)
    workflow.add_node("observe_and_store", observe_and_store)

    workflow.add_edge(START, "retrieve_memories")
    workflow.add_edge("retrieve_memories", "print_memory_titles")
    workflow.add_edge("print_memory_titles", "chat_with_memory")
    workflow.add_edge("chat_with_memory", "observe_and_store")
    workflow.add_edge("observe_and_store", END)

    return workflow.compile()
'''))

# ------------------------------------------------------------------
# utils/dashboard.py
# ------------------------------------------------------------------
cells.append(md("""## File 13 — `gfmemory/utils/dashboard.py`

Token-savings dashboard. Pure function that queries the DB and prints stats. No state, no reason to be a class.
"""))
cells.append(code('''# ============== gfmemory/utils/dashboard.py ==============

def print_dashboard(conn, collection, cfg) -> None:
    """Print the memory-savings dashboard to stdout."""
    chars_per_token = cfg["chars_per_token"]

    total_obs = conn.execute("SELECT COUNT(*) AS c FROM observations").fetchone()["c"]
    total_sessions = conn.execute("SELECT COUNT(*) AS c FROM sessions").fetchone()["c"]
    total_prompts = conn.execute("SELECT COUNT(*) AS c FROM user_prompts").fetchone()["c"]

    obs_rows = conn.execute(
        "SELECT title, subtitle, narrative, facts, discovery_tokens FROM observations"
    ).fetchall()

    read_tokens = sum(
        (len(r["title"] or "")
         + len(r["subtitle"] or "")
         + len(r["narrative"] or "")
         + len(r["facts"] or "[]")) // chars_per_token
        for r in obs_rows
    )
    disc_tokens = sum(r["discovery_tokens"] or 0 for r in obs_rows)
    savings = disc_tokens - read_tokens
    pct = (savings / disc_tokens * 100) if disc_tokens > 0 else 0

    print("=" * 60)
    print("  MEMORY GIRLFRIEND DASHBOARD")
    print("=" * 60)
    print(f"  Sessions: {total_sessions} | Observations: {total_obs} | "
          f"Prompts: {total_prompts} | ChromaDB: {collection.count()}")
    print(f"  Discovery tokens (work):   {disc_tokens:,}")
    print(f"  Read tokens (retrieval):   {read_tokens:,}")
    print(f"  Savings: {savings:,} tokens ({pct:.0f}%)")
'''))

# ------------------------------------------------------------------
# pipeline.py
# ------------------------------------------------------------------
cells.append(md("""## File 14 — `gfmemory/pipeline.py`

The **top-level orchestrator** — `MemoryGirlfriend`. Mirrors `TradingAgentsGraph`: its `__init__` wires every dependency via factories, and it exposes a tiny public API (`chat`, `summarize`, `dashboard`). The rest of the codebase doesn't know about Gemini, Chroma, or SQLite.

Framework check:

| Q | Answer |
|---|---|
| State? | ✅ Owns conn, collection, LLMs, graph |
| Data + behavior? | ✅ `chat()` meaningless without the wired pipeline |
| Multiple instances? | ✅ Could run one per user/project |
| Swap implementations? | ❌ One pipeline class |

3 yeses → class.
"""))
cells.append(code('''# ============== gfmemory/pipeline.py ==============
from langchain_core.messages import HumanMessage

from gfmemory.config import DEFAULT_CONFIG
from gfmemory.storage.sqlite_store import init_sqlite
from gfmemory.storage.chroma_store import init_chroma
from gfmemory.storage.memory_store import MemoryStore
from gfmemory.storage.retriever import MemoryRetriever
from gfmemory.llm.factory import create_chat_llm, create_observer_llm
from gfmemory.agents.chat_graph import build_chat_graph
from gfmemory.agents.summarizer import generate_session_summary
from gfmemory.utils.dashboard import print_dashboard


class MemoryGirlfriend:
    """Top-level orchestrator — wires storage + LLMs + graph together."""

    def __init__(self, cfg: dict | None = None):
        self.cfg = cfg or DEFAULT_CONFIG

        # storage layer
        self.conn = init_sqlite(self.cfg)
        self.collection = init_chroma(self.cfg)
        self.store = MemoryStore(self.conn, self.collection, self.cfg)
        self.retriever = MemoryRetriever(self.conn, self.collection)

        # llm layer
        self.chat_llm = create_chat_llm(self.cfg)
        self.observer_llm = create_observer_llm(self.cfg)

        # workflow
        self.graph = build_chat_graph(
            chat_llm=self.chat_llm,
            observer_llm=self.observer_llm,
            store=self.store,
            retriever=self.retriever,
            cfg=self.cfg,
        )

        self.session_id: str | None = None
        self.prompt_count = 0

    # ---------- session lifecycle ----------
    def start_session(self) -> str:
        self.session_id = self.store.create_session()
        self.prompt_count = 0
        return self.session_id

    def end_session(self):
        """Summarize the current session and mark it complete."""
        if not self.session_id:
            return None
        summary = generate_session_summary(
            self.conn, self.store, self.observer_llm, self.session_id
        )
        self.session_id = None
        return summary

    # ---------- chat ----------
    def chat(self, user_message: str) -> str:
        """Send one message through the memory-aware workflow."""
        if not self.session_id:
            self.start_session()

        state = {
            "messages": [HumanMessage(content=user_message)],
            "session_id": self.session_id,
            "prompt_count": self.prompt_count,
        }
        final = self.graph.invoke(state)
        self.prompt_count = final.get("prompt_count", self.prompt_count + 1)
        return final["messages"][-1].content

    # ---------- inspection ----------
    def dashboard(self) -> None:
        print_dashboard(self.conn, self.collection, self.cfg)

    def __repr__(self) -> str:
        return (
            f"MemoryGirlfriend(session={self.session_id!r}, "
            f"prompts={self.prompt_count}, "
            f"provider={self.cfg['llm_provider']})"
        )
'''))

# ------------------------------------------------------------------
# main.py
# ------------------------------------------------------------------
cells.append(md("""## File 15 — `main.py`

Thin entry point. Five real lines. All the work is delegated to `MemoryGirlfriend`.
"""))
cells.append(code('''# ============== main.py ==============
"""Entry point for Memory Girlfriend.

Usage:
    python main.py
"""
from dotenv import load_dotenv

from gfmemory.pipeline import MemoryGirlfriend


def main():
    load_dotenv()

    gf = MemoryGirlfriend()
    gf.start_session()
    print(gf)

    print("\\nType 'exit' to end the session.\\n")
    while True:
        user_msg = input("You: ").strip()
        if user_msg.lower() in {"exit", "quit"}:
            break
        if not user_msg:
            continue
        reply = gf.chat(user_msg)
        print(f"\\nGF: {reply}\\n")

    print("\\nGenerating session summary...")
    summary = gf.end_session()
    if summary:
        print(f"  Learned: {summary.learned}")
        print(f"  Completed: {summary.completed}")

    gf.dashboard()


if __name__ == "__main__":
    main()
'''))

# ------------------------------------------------------------------
# Recap
# ------------------------------------------------------------------
cells.append(md("""## Recap — what you've got

**15 files. Every one has a single clear responsibility.** When you want to change:

| Change | Touch only |
|---|---|
| Tune a prompt | `prompts.py` |
| Switch Gemini → OpenAI | `config.py` + add one `elif` in `llm/factory.py` |
| Swap ChromaDB → FAISS | `storage/chroma_store.py` (+ possibly `memory_store.py` add calls) |
| Add a new observation type | `storage/models.py` |
| Change retrieval logic | `storage/retriever.py` |
| Change the chat flow | `agents/chat_graph.py` |
| Add a new entry point (API/CLI) | Create a new file next to `main.py` — everything else is reusable |

**No change ever requires you to touch more than 1-2 files.** That's the whole point.

## Mapping to TradingAgents

| gfmemory file | TradingAgents equivalent |
|---|---|
| `config.py` / `DEFAULT_CONFIG` | `tradingagents/default_config.py` |
| `llm/factory.py` | `tradingagents/llm_clients/factory.py` |
| `storage/memory_store.py` | `tradingagents/agents/utils/memory.py` (FinancialSituationMemory) |
| `pipeline.py` / `MemoryGirlfriend` | `tradingagents/graph/trading_graph.py` / `TradingAgentsGraph` |
| `agents/chat_graph.py` | `tradingagents/graph/setup.py` (LangGraph wiring) |
| `main.py` (thin) | `main.py` (thin) |

Same playbook, different domain.

## How to use this notebook

1. Create each folder: `gfmemory/`, `gfmemory/storage/`, `gfmemory/llm/`, `gfmemory/agents/`, `gfmemory/utils/`.
2. Add empty `__init__.py` to every folder (including `gfmemory/` itself).
3. For each code cell above, copy its contents into the path shown in its header comment.
4. Make sure your `.env` has `GOOGLE_API_KEY=...`.
5. From the repo root: `python main.py`.

Then the next time you open the TradingAgents codebase, everything will feel familiar.
"""))

# ------------------------------------------------------------------
# write
# ------------------------------------------------------------------
nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.11"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}
out = HERE / "production_gf.ipynb"
out.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print(f"wrote {out}  ({len(cells)} cells)")
