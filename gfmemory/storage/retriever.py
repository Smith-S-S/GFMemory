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
            facts = "\n".join(f"    - {f}" for f in obs["facts"])
            parts.append(
                f"  {emoji} {obs['title']}\n"
                f"    {obs['subtitle']}\n"
                f"{facts}\n"
                f"    Context: {obs['narrative'][:300]}"
            )
        header = f"# Relevant Memories ({len(observations)} found)\n\n"
        return header + "\n".join(parts)
