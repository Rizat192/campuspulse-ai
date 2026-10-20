# CampusPulse AI

CampusPulse AI is an autonomous study assistant for students. It saves assignment deadlines, checks GitHub assignment repositories and builds a weekly study plan. The agent runs on Gemini with Google ADK, uses a custom MCP server for real data and actions, and is deployed to Vertex AI Agent Engine (Reasoning Engine).

## Demo video

[![CampusPulse AI demo](https://img.youtube.com/vi/7SRrtDjpz9k/hqdefault.jpg)](https://youtu.be/7SRrtDjpz9k)

Watch on YouTube: https://youtu.be/7SRrtDjpz9k

## Live deployment

| Component | Address |
|---|---|
| Agent on Vertex AI Agent Engine | `projects/186594060702/locations/us-central1/reasoningEngines/1684122235142406144` |
| MCP server on Cloud Run | `https://campus-mcp-186594060702.us-central1.run.app/mcp` |

![UI connected to the deployed agent](docs/ui_engine.jpg)

## Architecture

```mermaid
flowchart LR
    S[Student] --> UI[Streamlit UI]
    UI -->|stream_query| AE[Vertex AI Agent Engine<br/>ADK agent + Gemini 3.5 Flash]
    AE -->|function calling| FT[today, plan_week]
    AE -->|MCP, streamable HTTP| MCP[campus-mcp server<br/>FastMCP on Cloud Run]
    MCP --> FS[(Firestore)]
    MCP --> GH[GitHub REST API]
```

## Reasoning loop

1. Gemini reads the question and decides which tools it needs.
2. ADK runs the tool calls (MCP tools or local functions), several at once when they do not depend on each other.
3. The results go back to Gemini, which picks the next tool or writes the answer.

The UI shows every step live: model thoughts, each tool call with its arguments and each tool result.

![Reasoning steps in the UI](docs/ui_steps.jpg)

## Tools

| Tool | Type | Input | What it does |
|---|---|---|---|
| `add_deadline` | MCP | `course`, `title`, `due_date` (YYYY-MM-DD) | Saves a deadline to Firestore |
| `list_deadlines` | MCP | `course` (optional) | Returns saved deadlines sorted by date |
| `github_repo_status` | MCP | `repo` (owner/name) | Returns last push, last 3 commits and open issues from the GitHub API |
| `today` | Function | none | Returns today's date so the agent never guesses it |
| `plan_week` | Function | `deadlines`, `hours_per_day` | Splits study hours over 7 days, closer deadlines get more hours |

## MCP configuration

The MCP server is `mcp_server/server.py`, built with FastMCP. It uses the streamable HTTP transport on `/mcp` and listens on `PORT` (8080 by default).

| Variable | Where | Meaning |
|---|---|---|
| `USE_FIRESTORE` | MCP server | `1` stores deadlines in Firestore, otherwise in a local `deadlines.json` |
| `GITHUB_TOKEN` | MCP server | Optional token for a higher GitHub rate limit |
| `MCP_URL` | Agent | Address of the MCP server, for example `https://campus-mcp-xxxx.run.app/mcp` |

The agent connects with `McpToolset(connection_params=StreamableHTTPConnectionParams(url=MCP_URL))` in `campus_agent/agent.py`. Any other MCP client can use the same server with this config:

```json
{ "mcpServers": { "campus-mcp": { "url": "http://localhost:8080/mcp" } } }
```

## Repository structure

```
campus_agent/agent.py    ADK agent: instruction, function tools, MCP toolset
mcp_server/server.py     custom MCP server (FastMCP)
mcp_server/Dockerfile    container for Cloud Run
deploy.py                deployment to Vertex AI Agent Engine
app.py                   Streamlit UI
docs/                    presentation and screenshots
```

## Run locally

1. Create a venv with Python 3.12 (`python -m venv .venv`) and activate it (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on macOS and Linux).
2. Install packages with `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env`, fill your project and leave `AGENT_ENGINE_ID` empty. Run `gcloud auth application-default login` so the agent can call Gemini on Vertex AI.
4. Start the MCP server with `python mcp_server/server.py`.
5. In a second terminal start the UI with `streamlit run app.py`.

## Deploy to Google Cloud

1. Prepare the project (billing must be enabled):

```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project PROJECT_ID
gcloud services enable aiplatform.googleapis.com run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com firestore.googleapis.com storage.googleapis.com
gcloud storage buckets create gs://PROJECT_ID-campuspulse --location=us-central1
gcloud firestore databases create --location=us-central1
```

2. Deploy the MCP server to Cloud Run and put its URL plus `/mcp` into `MCP_URL` in `.env`:

```bash
gcloud run deploy campus-mcp --source mcp_server --region us-central1 --allow-unauthenticated --set-env-vars USE_FIRESTORE=1
```

3. Fill `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`, `STAGING_BUCKET` and `MODEL=gemini-3.5-flash` in `.env`, then deploy the agent:

```bash
python deploy.py
```

The script prints `AGENT_ENGINE_ID=projects/.../reasoningEngines/...`. Put this value into `.env`.

4. Run `streamlit run app.py`. The UI now sends every question to the deployed agent through the Agent Engine API.

Gemini 3.5 Flash is served from the Vertex AI `global` endpoint, so the agent sets `location="global"` for the model while Agent Engine itself runs in `us-central1`.

Vertex AI Reasoning Engine is now called Agent Engine (Agent Runtime in the newest Google docs). `client.agent_engines.create` creates the same `reasoningEngines` resource as `reasoning_engines.ReasoningEngine.create` in the older SDK.

## Demo questions

| Question | Tools the agent uses |
|---|---|
| Add ML homework 4 due 2026-10-29 | `add_deadline` |
| What is due this week? Plan 3 hours a day. | `today`, `list_deadlines`, `plan_week` |
| Check my repo owner/name and tell me if I am on track. | `github_repo_status`, `list_deadlines`, `today` |
