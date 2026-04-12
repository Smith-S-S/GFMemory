import os

DEFAULT_CONFIG = {
    
    # Providers
    "llm_provider": "google",
    "embedding_provider": "sentence_transformers", # optional: Open AI
    "vector_store": "chroma",
    "sql_provider": "sqlite",

    # --- LLM providers ---
    "llm_provider": "google",
    "chat_model": "gemini-flash-latest",
    "chat_temperature": 0.7,
    "observer_model": "gemini-flash-latest",
    "observer_temperature": 0.0,

    # --- embeddings ---
    "sentence_transformers_model": "all-MiniLM-L6-v2", # optional: text-embedding-3-small

    # DB
    "chroma_subdir": "gfmemory", # Chroma
    "table_name": "gfmemory.db", # SQLite

    # --- chroma ---
    "collection_name": "memory_girlfriend",

    # Persistence
    "vector_store_path": os.path.join(os.path.dirname(__file__), "storage/vector_db"),
    "sql_store_path": os.path.join(os.path.dirname(__file__), "storage/sqlite_db"),

    # --- memory behavior ---
    "project_name": "memory-girlfriend",
    "dedup_window_ms": 30_000,
    "retrieval_max_obs": 5,
    "chars_per_token": 4,  # rough estimator for dashboard
}