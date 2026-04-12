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
