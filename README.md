# MCP Project

A small MCP (Micro-Consulting Process) server that exposes helper tools backed by a local project context and Google's Gemini (via the `google-generativeai` client).

This README explains how to run the server locally, in Docker, and how to use the provided Makefile targets and example request files.

## Checklist
- Create a concise README describing the project and how to run it — Done
- Explain environment variables and security guidance — Done
- Show examples for local run, Docker, and Makefile usage — Done
- Include troubleshooting notes and next steps — Done

## What this project contains
- `server.py` — fast MCP server using `FastMCP`. Provides tools such as `ask_gemini`, `reset_project_knowledge`, and `get_project_summary`.
- `requirements.txt` — Python dependencies.
- `Dockerfile` and `compose.yaml` — containerization and compose configuration.
- `Makefile` — convenient targets (`build`, `query`, `shell`, etc.).
- `query.json`, `request.http` — example requests for the JSON-RPC / HTTP endpoints.
- `.env` — environment variables (do not commit secrets).

## Requirements
- Python 3.11+ (project uses Python 3.12 in Dockerfile)
- Docker & Docker Compose (optional, for containerized runs)
- A Gemini API key (if you want LLM responses)

## Environment variables
Create a `.env` file in the project root (this repo already includes one locally). Important variables used by `server.py`:
- `GEMINI_API_KEY` — required to call Gemini. Do NOT commit this value to source control.
- `MCP_TRANSPORT` — `http` (default) or `stdio`.
- `MCP_HOST` — host used when `MCP_TRANSPORT=http` (default `0.0.0.0` or `localhost` in `.env`).
- `MCP_PORT` — port used when `MCP_TRANSPORT=http` (default `3001`).

Note: The repository may already contain a `.env` with placeholder/example values. Replace the placeholder with your real API key locally and keep `.env` out of git.

## Run locally (development)
Install dependencies and run the server directly:

```bash
# create venv (optional but recommended)
python -m venv .venv
source .venv/bin/activate

# install dependencies
pip install -r requirements.txt

# export or set env vars (example for zsh / macOS):
# export GEMINI_API_KEY="<your_gemini_api_key>"
# export MCP_TRANSPORT=http
# export MCP_HOST=0.0.0.0
# export MCP_PORT=3001

# run the server
python server.py
```

The server will by default expose HTTP on the configured host/port, typically `http://localhost:3001`.

## Run with Docker
Build and run the image (uses the included `Dockerfile`):

```bash
docker build -t mcp_server:local .
docker run --env-file .env -p 3001:3001 -v "$PWD":/app -v /data/project:/data/project mcp_server:local
```

Or use the provided compose file:

```bash
docker compose -f compose.yaml up --build -d
```

The compose file mounts the local project into the container at `/data/project` — this is the default context directory used by the server.

## Makefile helpers
A convenient `Makefile` is included. Examples:

```bash
# Build the service image (uses `docker compose` under the hood)
make build

# Run the example query file (use `file=query.json`)
make query file=query.json

# Open a shell inside a temporary container
make shell

# Tear down containers and volumes
make down
```

## API / Usage examples
Two common ways to call the `ask_gemini` tool are shown in the repository: a JSON-RPC object (`query.json`) and a direct HTTP POST.

1) JSON-RPC (POST to server root)

The file `query.json` shows a JSON-RPC 2.0 payload. You can POST it directly:

```bash
curl -sS -X POST "http://localhost:3001/" \
  -H "Content-Type: application/json" \
  --data-binary @query.json
```

2) Direct tool endpoint

The server also exposes tool endpoints — for example `POST /ask_gemini` with a JSON body like:

```bash
curl -sS -X POST "http://localhost:3001/ask_gemini" \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the purpose of server.py?","context_files":["./run_locally.py"]}'
```

Responses will be text from the Gemini model (if configured) or an error message explaining a missing API key.

## Persistent data
By default the server uses `/data/project` as `CONTEXT_ROOT`. It stores a small cache file there named `.mcp_knowledge_cache.json` to keep "persistent project knowledge" between runs. When using Docker, make sure that path is mounted to persist knowledge across container restarts.

## Security & privacy
- Never commit real API keys to the repository. Add `.env` to `.gitignore` if not already ignored.
- The server will send project files (the ones you request) to Gemini for context. Only run with a key you trust, and avoid sending private secrets in files.

## Troubleshooting
- If the server returns: "Error: Gemini API key is not configured..." — ensure `GEMINI_API_KEY` is set in your environment or `.env`.
- If you cannot reach the HTTP endpoint, confirm `MCP_TRANSPORT` is `http` and the host/port match your `docker`/local run.
- If Docker Compose fails, try `docker compose -f compose.yaml up --build` and inspect logs with `docker compose -f compose.yaml logs -f`.

## Next steps / Improvements
- Add more robust tests and CI.
- Add an example `.env.example` with placeholders (no secrets).
- Add an interface to control which files are sent to the LLM more granularly.

---

If you want, I can also:
- add `.env.example` and update `.gitignore` to ensure secrets are never accidentally committed,
- add a small smoke test script that posts `query.json` and asserts a non-empty response.

