def create(provider, model, system_prompt, tools):
    """Add a provider: write llm/<name>.py implementing RealtimeLLM and register it here."""
    if provider == "gemini":
        from .gemini_live import GeminiLive
        return GeminiLive(model, system_prompt, tools)
    raise ValueError(f"unknown LLM_PROVIDER: {provider}")
