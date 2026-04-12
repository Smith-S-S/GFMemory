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