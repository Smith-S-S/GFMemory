import chromadb
from chromadb.utils import embedding_functions
from pathlib import Path

def init_chroma(cfg):
    """Create/load the persistent Chroma collection defined by cfg."""
    chroma_dir = Path(cfg["vector_store_path"]) / cfg["chroma_subdir"]
    client = chromadb.PersistentClient(path=chroma_dir)
    embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=cfg["sentence_transformers_model"]
    )
    collection = client.get_or_create_collection(
        name=cfg["collection_name"],
        embedding_function=embedding_fn,
    )
    return collection
