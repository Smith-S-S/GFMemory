# Memory Girlfriend: Unlimited Memory Architecture

## What We're Building

A chat system with **unlimited conversation memory** — inspired by [claude-mem](https://github.com/thedotmack/claude-mem). The system remembers everything you've ever discussed, retrieves the most relevant context for each new message, and tracks every interaction automatically.

**Project Name:** `project_Memory_Girlfriend.ipynb`

---

## What Makes "Unlimited Memory" So Popular?

### The Core Problem
LLMs have a fixed context window (e.g., 128K tokens for Gemini). Once a conversation exceeds that limit, older messages are lost. This means:
- The AI "forgets" what you discussed 2 hours ago
- No cross-session memory — every new chat starts from zero
- No way to recall decisions, learnings, or patterns from past work

### The Solution: Observe → Compress → Retrieve
Instead of stuffing raw conversation history into the context window, claude-mem:

1. **Observes** every interaction (user messages, AI responses, tool calls)
2. **Compresses** each interaction into structured "observations" — small, searchable records (~50-100 tokens each vs. thousands in the raw conversation)
3. **Retrieves** only the most relevant observations when needed, using semantic search

**Result:** 97% token savings. You get the knowledge from 76,000 tokens of work distilled into ~2,000 tokens of context.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    MEMORY GIRLFRIEND SYSTEM                   │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌──────────┐    ┌──────────────┐    ┌──────────────────┐   │
│  │   User    │───>│  Chat Engine  │───>│  LLM (Gemini)    │   │
│  │  Message  │    │  (LangGraph)  │    │  Generate Reply   │   │
│  └──────────┘    └──────┬───────┘    └──────────────────┘   │
│                         │                                     │
│                    ┌────▼─────┐                               │
│                    │ Observer  │ <-- Watches EVERY interaction │
│                    │  Agent    │                               │
│                    └────┬─────┘                               │
│                         │                                     │
│              ┌──────────▼──────────┐                         │
│              │   Dual Database     │                         │
│              │                     │                         │
│              │  ┌───────────────┐  │                         │
│              │  │    SQLite     │  │  Structured storage:    │
│              │  │  (Relational) │  │  sessions, observations,│
│              │  │               │  │  summaries, timeline    │
│              │  └───────────────┘  │                         │
│              │                     │                         │
│              │  ┌───────────────┐  │                         │
│              │  │   ChromaDB    │  │  Vector embeddings:     │
│              │  │   (Vector)    │  │  semantic search,       │
│              │  │               │  │  similarity matching    │
│              │  └───────────────┘  │                         │
│              └─────────────────────┘                         │
│                         │                                     │
│              ┌──────────▼──────────┐                         │
│              │   3-Layer Retrieval  │                         │
│              │                     │                         │
│              │  1. Search → IDs    │ ~50-100 tokens/result   │
│              │  2. Timeline → ctx  │ chronological context   │
│              │  3. Fetch → full    │ ~500-1000 tokens/result │
│              └─────────────────────┘                         │
└─────────────────────────────────────────────────────────────┘
```

---

## Database Strategy: Why TWO Databases?

### SQLite — The Source of Truth
SQLite stores **structured, relational data** with exact querying:

| Table | Purpose |
|-------|---------|
| `sessions` | Track each conversation session (when it started, project, status) |
| `observations` | The compressed memory records — title, narrative, facts, concepts, files touched |
| `session_summaries` | End-of-session summaries: what was requested, investigated, learned, completed |
| `user_prompts` | Every user message with timestamps |
| `sdk_sessions` | Links content sessions to memory sessions |

**Key Design Patterns:**
- **Content-hash deduplication**: Before inserting an observation, compute SHA256 of (session_id + title + narrative). Skip if duplicate exists within 30-second window.
- **JSON columns**: `facts`, `concepts`, `files_read`, `files_modified` stored as JSON arrays — queryable via SQLite's `json_each()`.
- **FTS5 full-text search**: Virtual tables with triggers for real-time sync. Enables fast keyword search.
- **Migration system**: Versioned schema migrations (7 versions) for safe upgrades.
- **WAL mode**: Write-Ahead Logging for concurrent read/write without locking.

### ChromaDB — The Semantic Brain
ChromaDB stores **vector embeddings** for semantic similarity search:

- Each observation field becomes a **separate vector document** (narrative, each fact, etc.)
- Uses sentence-transformer embeddings (all-MiniLM-L6-v2)
- Enables "fuzzy" queries: *"How did we handle authentication?"* finds observations about login, OAuth, JWT, etc.
- Metadata filtering by project, type, date range
- Synced from SQLite in real-time + backfill on startup

**Why both?**
- SQLite is fast for exact queries: "get observation #42", "all observations today", "filter by type=bugfix"
- ChromaDB is essential for semantic search: "find anything related to database performance"
- Together they enable the 3-layer retrieval pattern

---

## Execution Tracking: What Gets Saved

### Every Interaction Is Captured

| Event Type | What's Saved | Where |
|-----------|-------------|-------|
| **User message** | Full prompt text, timestamp, session ID | `user_prompts` table + ChromaDB |
| **Tool calls** | Tool name, input params, output result, timestamp | Passed to Observer Agent |
| **AI responses** | Processed by Observer into observations | `observations` table + ChromaDB |
| **File operations** | Files read and modified during session | `files_read`, `files_modified` in observations |
| **Session lifecycle** | Start time, end time, status (active/completed) | `sessions` + `sdk_sessions` tables |

### The Observer Agent Pipeline

```
Raw Event (tool call, response, etc.)
    │
    ▼
┌──────────────────────────────┐
│  Observer Agent (2nd LLM)    │
│                              │
│  Receives: <observed_from_primary_session>
│    <what_happened>tool_name</what_happened>
│    <parameters>{...}</parameters>
│    <outcome>{...}</outcome>
│  </observed_from_primary_session>
│                              │
│  Produces structured XML:    │
│  <observation>               │
│    <type>feature</type>      │
│    <title>Added login</title>│
│    <facts>                   │
│      <fact>Uses JWT</fact>   │
│    </facts>                  │
│    <narrative>Full story</narrative>
│    <concepts>                │
│      <concept>how-it-works</concept>
│    </concepts>               │
│  </observation>              │
└──────────────────────────────┘
    │
    ▼
Stored in SQLite + Synced to ChromaDB
```

---

## Memory Management: How Interactions Are Summarized

### Observation Structure (The Unit of Memory)

Each observation is a compressed, searchable record:

```
┌─────────────────────────────────────────────┐
│ Observation #298                             │
├─────────────────────────────────────────────┤
│ Type: 🟣 feature                            │
│ Title: Created comprehensive tutorial        │
│ Subtitle: LangGraph tutorial notebook        │
│ Facts:                                       │
│   - Uses StateGraph with TypedDict           │
│   - Covers conditional edges and routing     │
│   - Includes ReAct agent with tools          │
│ Narrative: Built a step-by-step LangGraph    │
│   tutorial covering core concepts through    │
│   agent building with tool integration...    │
│ Concepts: [how-it-works, pattern]            │
│ Files: [notebook/tutorial.ipynb]             │
│ Discovery Tokens: 12,450 (cost to create)   │
│ Read Tokens: ~350 (cost to retrieve)         │
└─────────────────────────────────────────────┘
```

### Session Summaries (End-of-Session Compression)

When a session ends, the Observer produces a structured summary:

```xml
<summary>
  <request>What the user asked for</request>
  <investigated>What was explored and examined</investigated>
  <learned>Key learnings about how things work</learned>
  <completed>What work was finished and shipped</completed>
  <next_steps>What to work on next</next_steps>
  <notes>Additional insights</notes>
</summary>
```

### Token Economics

| Metric | Value |
|--------|-------|
| Raw conversation | ~76,000 tokens |
| Compressed observations | ~2,000 tokens |
| Savings | **97%** |
| Cost to read 1 observation | ~50-100 tokens (index) |
| Cost to read full details | ~500-1000 tokens |

---

## The 3-Layer Retrieval Pattern

This is the **core innovation** — never load everything at once:

### Layer 1: Search (Cheap — ~50-100 tokens/result)
```
search("authentication bug") → Returns index table:
  ID #42 | "Fixed JWT token expiry" | 2024-03-15 | bugfix
  ID #38 | "Added OAuth2 flow"      | 2024-03-10 | feature
  ID #35 | "Auth middleware setup"   | 2024-03-08 | change
```

### Layer 2: Timeline (Context — shows what was happening around a result)
```
timeline(anchor=#42, depth=3) → Chronological context:
  #40 | "Database migration for users table" | change
  #41 | "API endpoint for login"             | feature
  #42 | "Fixed JWT token expiry"             | bugfix  ← anchor
  #43 | "Added rate limiting"                | feature
  #44 | "Deployed auth system"               | change
```

### Layer 3: Fetch (Full details — only for relevant IDs)
```
get_observations([42, 38]) → Complete records with narrative, facts, files
```

**Why this matters:** Loading 100 observation summaries costs ~5,000 tokens. Loading 100 full observations would cost ~75,000 tokens. The 3-layer pattern gives you 10x savings.

---

## Key System Prompts

### 1. Observer Identity Prompt
```
"You are a Claude-Mem, a specialized observer tool for creating searchable
memory FOR FUTURE SESSIONS. Record what was LEARNED/BUILT/FIXED/DEPLOYED/
CONFIGURED, not what you (the observer) are doing."
```

### 2. Observer Role Prompt
```
"Your job is to monitor a different Claude Code session happening RIGHT NOW,
with the goal of creating observations and progress summaries as the work
is being done LIVE by the user."
```

### 3. Recording Focus Prompt
```
"Focus on deliverables and capabilities:
- What the system NOW DOES differently (new capabilities)
- What shipped to users/production (features, fixes, configs, docs)
- Changes in behavior, architecture, or data flow"
```

### 4. Skip Guidance Prompt
```
"Skip routine operations:
- Empty status checks
- Package installations with no errors
- Simple file listings
- Repetitive operations you've already documented"
```

### 5. Observation Types
| Type | Emoji | Description |
|------|-------|-------------|
| `bugfix` | 🔴 | Bug fixes |
| `feature` | 🟣 | New features |
| `refactor` | 🔄 | Code refactoring |
| `change` | ✅ | General changes |
| `discovery` | 🔵 | Learnings and discoveries |
| `decision` | ⚖️ | Architecture/design decisions |

### 6. Concept Categories
| Concept | Description |
|---------|-------------|
| `how-it-works` | Understanding mechanisms |
| `why-it-exists` | Purpose or rationale |
| `what-changed` | Modifications made |
| `problem-solution` | Issues and their fixes |
| `gotcha` | Traps or edge cases |
| `pattern` | Reusable approaches |
| `trade-off` | Pros/cons of decisions |

---

## How We'll Build It (Tutorial Plan)

### Phase 1: Database Setup
- Set up SQLite with the core schema (sessions, observations, summaries)
- Set up ChromaDB with sentence-transformer embeddings
- Build sync layer between them

### Phase 2: Observation System
- Define the observation data model
- Build the Observer Agent (uses Gemini to compress interactions)
- Implement content-hash deduplication

### Phase 3: Retrieval System
- Implement the 3-layer search pattern
- Build semantic search via ChromaDB
- Build timeline queries via SQLite
- Build the get_observations fetcher

### Phase 4: Chat Integration
- Build a LangGraph chat workflow with memory injection
- On each user message: retrieve relevant context → inject into prompt → generate reply
- After each reply: observe the interaction → store observation

### Phase 5: Context Assembly
- Build the context builder that formats retrieved memories
- Implement token economics tracking
- Show the memory dashboard

---

## What You'll Learn

By the end of this tutorial, you'll understand:

1. **Why dual databases** — relational + vector = structured queries + semantic search
2. **The Observer pattern** — using a 2nd LLM to compress interactions into searchable records
3. **3-layer retrieval** — the token-efficient pattern for accessing large memory stores
4. **Token economics** — how 76K tokens of work becomes 2K tokens of context (97% savings)
5. **Content-hash dedup** — preventing duplicate memories
6. **Session lifecycle** — tracking conversations from start to finish
7. **Context assembly** — building the optimal context window from memory fragments
