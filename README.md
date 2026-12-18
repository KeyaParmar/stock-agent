# Stock agent

A command-line AI agent in plain Python (no agent framework). It sends your
prompt to an LLM, lets the LLM call tools from MCP servers listed in
`.mcp.json`, saves a full transcript in SQLite, and remembers facts about the
user across runs in Chroma.

## Setup (Python 3.10+ and `uv` for `uvx`)
    python3 -m venv .venv
    source .venv/bin/activate          # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export LLM_API_KEY=your_key        # PowerShell: $env:LLM_API_KEY="your_key"
    python agent.py -p "What is Infosys trading at on NYSE, converted to INR?"
    python show_runs.py                # list runs; add a run number to see its steps
    python test_agent.py               # offline tests (fake LLM, no network)

The default LLM is Gemini (free tier) through its OpenAI-compatible endpoint.
For another provider set `LLM_BASE_URL` and `LLM_MODEL`. The first run that
saves a memory downloads Chroma's small embedding model (about 80 MB).
Use `-u name` to keep separate memories for different users.

## How it works
1. `main()` reads the prompt, starts a run record in SQLite and connects to
   every MCP server in `.mcp.json` (stdio or HTTP).
2. Saved facts are loaded from Chroma and put in the system prompt.
3. Loop (max 10 steps): send messages and tool list to the LLM. If it asks for
   tools, run them (MCP tools, `remember`, `forget`, `calculate`), add results
   to the conversation and repeat. If it answers in text, that is the answer.
4. Every step is written to SQLite as it happens, then the answer is printed.

## Design choices
- **No framework.** The loop is small, and the task asked for our own logic.
- **Provider-independent.** OpenAI-compatible client, configured by env vars.
  API keys are never in code.
- **Transcript schema.** `runs` has one row per invocation (user, prompt,
  model, status, answer, timestamps). `events` has one row per step (role,
  content, tool, args, is_error, raw message, time). Each event is committed
  immediately, so a crashed run still leaves a record.
- **Memory.** Chroma with one record per fact, ID `user|key`, so a repeated
  `remember` overwrites and `forget` deletes (this is how "I sold TCS" works).
  Keys are normalised in code (for example `holding:INFY`). All facts are
  loaded into the prompt while there are 50 or fewer, because a portfolio
  total must not miss a holding; above that, the closest 50 are retrieved.
- **Errors go back to the model.** Tool failures, bad arguments and timeouts
  are returned as text, so the agent can retry (for example with a corrected
  ticker). A failing MCP server is skipped with a warning, and tool calls time
  out after 30 seconds.
- **Arithmetic uses a `calculate` tool** (built on `ast`, never `eval`),
  because the LLM made a rounding slip when doing the sums itself.

## Status
Works (run live with Gemini and Yahoo Finance): all prompts from the task.
Memory persists across separate runs, transcripts are saved, a broken MCP
server is skipped, and `calculate` is used for portfolio sums.

Known issues and next steps:
- Holdings are free-text facts with model-chosen keys (normalised in code). A
  structured holdings table (symbol, exchange, quantity) would be safer.
- The model has to choose to call `remember`; nothing enforces it.
- Ticker symbols are guessed by the model (Policybazaar is hardcoded in the
  prompt). A symbol-search tool would fix this.
- Prices can have different timestamps (a US close vs a live Indian price).
  The agent does not flag this yet.
- Tool output is trusted, so there is no protection against prompt injection.
- Tests use a fake LLM and fake embeddings. The MCP connection and Chroma were
  checked by hand, not by automated tests.
- Free Gemini models sometimes return 503; the client retries, then the run
  is recorded as an error.
- Chroma needs `tokenizers<1`: version 1.0 broke saving. I found it through
  the transcript table, because the model had said "saved" anyway.

## How I used AI
I used Claude to generate the first version of the code and README, and
GitHub Copilot to understand the code and to add the calculate tool,
memory key normalisation and MCP error handling. I set up the project,
ran every prompt live with Gemini and Yahoo Finance, and debugged the
Chroma memory failure (a tokenizers 1.0 incompatibility) by reading the
error in the transcript table. I read through the code to understand how
the agent loop, MCP connection, memory and transcript schema work.

## Sample output (run on 18 Dec 2026)
**What is Infosys trading at on NYSE, converted to INR?**

    Infosys (NYSE: INFY) is currently trading at $11.92 USD.
    USD/INR rate (INR=X): 92.08. $11.92 x 92.08 = approx. Rs 1,097.59 per share.

**Remember that I hold 10 shares of Infosys on NYSE and 5 shares of TCS.**

    I have successfully recorded that you hold:
    - 10 shares of Infosys (NYSE: INFY)
    - 5 shares of TCS (NSE: TCS.NS)

**What is my portfolio worth today in INR?** (separate run)

    Infosys (INFY): 10 shares, $11.93, rate 92.4575 -> Rs 11,030.18
    TCS (TCS.NS): 5 shares, Rs 2,506.60 -> Rs 12,533.00
    Total Portfolio Worth: Rs 23,563.18

**I sold all my TCS shares. What is my portfolio worth now?**

    Your current portfolio consists of Infosys (INFY): 10 shares @ $11.93.
    USD: $119.30  |  INR: Rs 11,030.18 (at 92.4575 INR/USD)

**Compare the share prices of Policybazaar and TCS.**

    Policybazaar (POLICYBZR.NS): Rs 1,178.50
    Tata Consultancy Services (TCS.NS): Rs 2,509.20
    TCS is trading higher than Policybazaar.

**What is the stock price for Turtlemint today?**

    The stock price for Turtlemint (TURTLEMINT.NS) on the NSE is Rs 56.01
    (down Rs 1.50, -2.61% from the previous close of Rs 57.51).
    (The model first tried the symbol TURTLEMINT, got a 404 from Yahoo, saw
    the error and retried with TURTLEMINT.NS.)