# LLM Agent Sandbox Demo

A minimal demo agent that:
1) Takes a natural-language task,
2) Asks an LLM to **generate Python code**,
3) Executes the code in a **sandboxed subprocess**,
4) Shows **stdout/stderr/results**,
5) Lets you **re-run** with the new context (iterative loop).

## Quick Start

### 0) Prereqs
- Docker installed (for running the demo).
- An LLM provider API key set as an environment variable:
  - For OpenAI: `OPENAI_API_KEY`
  - For Google Gemini (optional): `GEMINI_API_KEY`

### 1) Build & Run
```bash
docker compose up --build
# then open http://localhost:7860
```

> By default the app expects **OpenAI**. To switch to Gemini, set `PROVIDER=gemini` (see compose file).

### 2) Use the UI
- Enter a task like: _"Generate code to compute Fibonacci(30) and plot the sequence lengths."_ 
- The agent will produce code, run it in a sandbox, and display the logs/output.
- You can click **"Re-run with new context"** to allow the agent to refine and try again.

## Security Notice
This demo uses a **best-effort** sandbox (separate Python process with resource limits,
disabled networking and file I/O). It is **not** a perfect security boundary. Do **not**
run untrusted code in production this way. For higher isolation, consider running the
execution inside an ephemeral Docker container with strict limits and **no access** to
the Docker socket.

## Project Structure
```
.
├── Dockerfile
├── docker-compose.yml
├── README.md
├── requirements.txt
├── src
│   ├── agent_loop.py
│   └── sandbox.py
└── ui.py
```

## Switching Providers
- **OpenAI** (default): set `OPENAI_API_KEY`.
- **Gemini**: set `PROVIDER=gemini` and `GEMINI_API_KEY` (compose file shows how).

## Troubleshooting
- If the LLM complains about JSON parsing, just re-run; the agent validates and retries once.
- Increase the sandbox time/memory limits in `src/sandbox.py` if your tasks need more resources.
