from IPython.core import application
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
    def create_session(self)->str:
        """Create a new session and return its ID."""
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

    
    def complete_session(self, session_id:str):
        """Mark a session as completed."""
        self.conn.execute(
            "UPDATE sessions SET status='completed' WHERE session_id=?", (session_id,)
        )
        self.conn.commit()


    # ---------- user prompts ----------
    def store_user_prompt(self, session_id: str, prompt_text: str, prompt_number: int) -> int:
        """Store a user prompt. And return the row id."""
        now = datetime.utcnow()
        cur = self.conn.execute(
            "INSERT INTO user_prompts (session_id, prompt_number, prompt_text, created_at, created_at_epoch) "
            "VALUES (?, ?, ?, ?, ?)",
            (session_id, prompt_number, prompt_text, now.isoformat(),
             int(now.timestamp() * 1000)),
        )
        self.conn.commit()
        return cur.lastrowid # It returns the ID of the last row that was inserted into the database.


    # ---------- observations ----------
    def store_observation(self, session_id: str, obs: Observation,
                          discovery_tokens: int = 0) -> Optional[int]: # This function returns either an int OR None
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

        #Think of a notebook:
        #Instead of writing:
            #“Meeting: We discussed deadlines. Deadline is Friday. Alice is responsible.”
        #You split into:
            #📝 Summary
            #📌 Fact 1
            #📌 Fact 2
            #🏷️ Title

        #👉 Easier to search later!

    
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

