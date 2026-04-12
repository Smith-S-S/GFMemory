from typing import TypedDict, Annotated

from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages

from gfmemory.prompts import CHAT_SYSTEM_PROMPT
from gfmemory.storage.models import OBSERVATION_TYPES
from gfmemory.agents.observer import observer_agent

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
            obs = observer_agent(observer_llm, user_msg, ai_resp)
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