# GFMemory (The AI that never forgets your fights)

GFMemory is a memory-aware conversational AI built using LangGraph and LangChain. It uses an architectural design involving dual-write storage. Every conversation is analyzed by an observer agent which extracts detailed observations, and these facts are then saved to a dual-store memory consisting of:
- **SQLite**: Structured storage for session logs, human user prompts, system observations, and session summaries.
- **ChromaDB**: A vector database used to semantically search existing observations to enrich the current chat context.

## Requirements

The project uses `uv` for dependency management and requires **Python 3.12+**. 

You also need a Gemini API key from Google since the default Language Model is configured to use Google's Gemini Flash model (`gemini-flash-latest`). 

## Installation

1. Create the virtual environment using `uv`:
   ```bash
   uv venv  
   ```
2. Sync the project dependencies:
   ```bash
   uv sync   
   ```
3. Activate the virtual environment:
   - On Windows:
     ```cmd
     .venv\Scripts\activate  
     ```
   - On macOS/Linux:
     ```bash
     source .venv/bin/activate
     ```

## Configuration

1. Create a `.env` file in the root directory (where `main.py` is located).
2. Add your Google API Key:
   ```env
   GOOGLE_API_KEY="your-google-api-key-here"
   ```

*(Optional)* You can change variables such as the underlying Embedding models, API providers, and paths inside `gfmemory/config.py`.

## Running the Application

To start a new chat session, execute the `main.py` script from the project root:

```bash
python main.py
```

### Usage
- Once started, you will be in an interactive terminal session where you can chat with the assistant.
- In the background, an observer agent constantly parses your conversation, isolates facts and new pieces of information, and dumps them into your SQLite database and ChromaDB.
- Previous memories will be retrieved using embeddings and automatically supplied into the prompt of the AI, allowing it to remember past contexts.
- Type `exit` or `quit` when you are done. The system will trigger a session summarization over the entire conversation and print out a detailed dashboard of the memory usage statistics.

## Project Structure

- `main.py`: Entrypoint used to initialize `MemoryGirlfriend` and expose the CLI chat loop.
- `gfmemory/config.py`: Primary configuration dictionary for paths, database configs, model definitions, and general application-level options.
- `gfmemory/pipeline.py`: The `MemoryGirlfriend` main orchestrator class wiring together Storage, LLMs, and Graph Layers.
- `gfmemory/agents/`: LLM definitions.
  - `chat_graph.py`: Houses the core workflow via a LangGraph state graph.
  - `observer.py`: Dedicated bot logic for analyzing text, isolating concepts, and drafting precise `Observation` records.
  - `summarizer.py`: Generates the post-chat summaries.
- `gfmemory/llm/`: Setup for AI instances and parsers.
  - `factory.py`: Methods to build standard Chat LLM and the strictly-instructed Observer LLM.
- `gfmemory/storage/`: Stores logic handling the synchronous read/writes into Chroma and SQLite.
  - `retriever.py`: Multi-stage RAG logic fetching from Vectors and hydrating with structured info to construct the AI context window.
  - `memory_store.py`: Abstraction wrapper mapping identical writes across both standard SQL and Vectors.

### Directory Tree
```text
GFMemory/
├── .env
├── .gitignore
├── README.md
├── main.py
├── pyproject.toml
├── uv.lock
└── gfmemory/
    ├── pipeline.py
    ├── prompts.py
    ├── config.py
    ├── agents/
    │   ├── chat_graph.py
    │   ├── observer.py
    │   └── summarizer.py
    ├── llm/
    │   ├── factory.py
    │   └── parsers.py
    ├── storage/
    │   ├── chroma_store.py
    │   ├── memory_store.py
    │   ├── models.py
    │   ├── retriever.py
    │   ├── sqlite_store.py
    │   ├── sqlite_db/
    │   │   └── database.py
    │   └── vector_db/
    │       ├── base.py
    │       ├── chroma_store.py
    │       └── factory.py
    └── utils/
        ├── dashboard.py
        └── logger.py
```