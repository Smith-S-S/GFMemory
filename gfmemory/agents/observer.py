from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage

from gfmemory.prompts import OBSERVER_SYSTEM_PROMPT
from gfmemory.llm.parsers import parse_observation_xml
from gfmemory.storage.models import Observation

def observer_agent(observer_llm, user_prompt:str, ai_response:str):
    """Compress one user/AI turn into an Observation (or None if skipped)."""
    prompt = (
        "<interaction>\n"
        f"  <user_message>{user_prompt}</user_message>\n"
        f"  <ai_response>{ai_response}</ai_response>\n"
        "</interaction>\n"
        "Analyze and create observation."
    )
    response = observer_llm.invoke([
        SystemMessage(content=OBSERVER_SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ])
    return parse_observation_xml(response.content)