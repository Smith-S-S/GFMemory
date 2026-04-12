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

        # Storage Layer
        self.conn = init_sqlite(self.cfg)
        self.collection = init_chroma(self.cfg)
        self.store = MemoryStore(self.conn, self.collection, self.cfg)
        self.retriever = MemoryRetriever(self.conn, self.collection)

        # LLM Layer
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