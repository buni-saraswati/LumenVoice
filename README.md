# Voice agent over ad data (Gemini Live + MCP)

Python 3.11+. Copy the `dataset` folder here (or point DATA_DIR at it).

    pip install -r requirements.txt
    cp .env.example .env      # add GEMINI_API_KEY
    python -m unittest
    python main.py --text     # check tool choice first
    python main.py            # voice, with headphones

Try: "Which Nike ad was cheapest?" then "And by region?"

Layout: `data.py` queries, `mcp_server.py` exposes them, `tools.py` MCP client,
`agent.py` orchestration, `llm/` providers (only `gemini_live.py` imports the vendor SDK),
`events.py` JSONL log in `logs/` for evaluation (it holds transcripts: treat as private).

Adding a provider: implement `RealtimeLLM` in `llm/`, register it in `llm/__init__.py`.
It must take 16 kHz PCM in and emit 24 kHz, or resample inside the adapter.
