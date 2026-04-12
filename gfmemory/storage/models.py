from dataclasses import dataclass, field
from typing import Optional

# Observation type vocabulary — keys used in SQL, emojis for display
OBSERVATION_TYPES = {
    "bugfix":    {"label": "Bug Fix",   "emoji": "\U0001f534"},
    "feature":   {"label": "Feature",   "emoji": "\U0001f7e3"},
    "refactor":  {"label": "Refactor",  "emoji": "\U0001f504"},
    "change":    {"label": "Change",    "emoji": "\u2705"},
    "discovery": {"label": "Discovery", "emoji": "\U0001f535"},
    "decision":  {"label": "Decision",  "emoji": "\u2696\ufe0f"},
}


CONCEPT_TYPES = [
    "how-it-works",
    "why-it-exists",
    "what-changed",
    "problem-solution",
    "gotcha",
    "pattern",
    "trade-off",
]


@dataclass
class Observation:
    """A compressed memory record — the atomic unit of what the system remembers."""
    type: str #REQUIRED
    title: str #REQUIRED
    subtitle: str = ""
    facts: list[str] = field(default_factory=list)
    narrative: str = ""
    concepts: list[str] = field(default_factory=list)

@dataclass
class SessionSummary:
    """End-of-session summary — one row per session in session_summaries."""
    request: str = ""
    investigated: str = ""
    learned: str = ""
    completed: str = ""
    next_steps: str = ""
    notes: str = ""
