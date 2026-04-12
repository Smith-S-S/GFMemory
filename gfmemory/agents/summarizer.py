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

    conversation = "\n".join(f"User: {p['prompt_text']}" for p in prompts)
    response = observer_llm.invoke([
        SystemMessage(content=SUMMARY_PROMPT),
        HumanMessage(content=f"Conversation:\n{conversation}"),
    ])
    summary = parse_summary_xml(response.content)

    store.store_summary(session_id, summary, discovery_tokens=300)
    store.complete_session(session_id)
    return summary