# Stock agent

## Setup (Python 3.10+, and `uv` for `uvx`)
    python -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export LLM_API_KEY=your_key        # PowerShell: $env:LLM_API_KEY="your_key"
    python agent.py -p "What is Infosys trading at on NYSE, converted to INR?"
    python show_runs.py                # inspect transcripts
    python test_agent.py               # offline tests

Default LLM is Gemini (free tier). For another OpenAI-compatible provider set
`LLM_BASE_URL` and `LLM_MODEL`. The first real run downloads Chroma's small embedding model.

## Design
- **Plain loop**: call model, run requested tools, send results back, repeat (max 10 steps).
- **MCP**: tools are discovered at startup from `.mcp.json` (stdio or HTTP), names prefixed by server.
- **Schema**: `runs` (one per invocation) and `events` (one per step, committed immediately).
- **Memory**: Chroma, one record per fact with a stable key, so updates overwrite and sales delete.
  All facts are injected while there are 50 or fewer, because a portfolio total must not miss a holding.

## Status
Works: all prompts from the task, run live with Gemini and Yahoo Finance.
Memory persists across runs, transcripts are saved in SQLite, arithmetic
goes through a calculate tool, and a failing MCP server is skipped.

Known issues / next steps:
- Holdings are stored as free text with model-chosen keys (normalised in
  code). A structured holdings table would be safer.
- The model must choose to call remember; nothing enforces it.
- Ticker symbols are guessed by the model (Policybazaar is hardcoded in
  the prompt). A symbol-search tool would fix this.
- Prices from different markets can have different timestamps (a US
  close vs a live Indian price). The agent doesn't flag that yet.
- Tool output is trusted (no protection against prompt injection).
- Tests use a fake LLM; MCP and Chroma were checked manually.
- Chroma needs tokenizers<1 (1.0 broke saving; found via the transcript).

## How I used AI
I used Claude to generate the first version of the code and README, and Copilot to extend it.
(Edit this to describe what you actually did, checked and changed.)

## Sample output
(Paste real terminal output here.)
