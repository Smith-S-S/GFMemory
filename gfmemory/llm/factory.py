def create_chat_llm(cfg: dict):
    """Create the main chat LLM (higher temperature for personality)."""
    provider = cfg["llm_provider"]
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=cfg["chat_model"],
            temperature=cfg["chat_temperature"],
        )
    # elif provider == "openai":
    #     from langchain_openai import ChatOpenAI
    #     return ChatOpenAI(model=cfg["chat_model"], temperature=cfg["chat_temperature"])
    raise ValueError(f"Unknown llm_provider: {provider!r}")


def create_observer_llm(cfg):
    """Create the observer LLM (temperature 0 for deterministic XML output)."""
    provider = cfg["llm_provider"]
    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=cfg["observer_model"],
            temperature=cfg["observer_temperature"],
        )
    raise ValueError(f"Unknown llm_provider: {provider!r}")