# CampusPulse AI

A study assistant for students that saves assignment deadlines, checks GitHub assignment repositories and builds a weekly study plan. The agent runs on Gemini with Google ADK, uses a custom MCP server for real data and actions and is deployed to Vertex AI Agent Engine. Built for a GDG Astana hackathon.

[![Demo video](https://img.youtube.com/vi/7SRrtDjpz9k/hqdefault.jpg)](https://youtu.be/7SRrtDjpz9k)

## How it works

```mermaid
flowchart LR
    S[Student] --> UI[Streamlit UI]
    UI --> AE[ADK agent + Gemini on Agent Engine]
    AE --> FT[today, plan_week]
    AE -->|MCP| MCP[campus-mcp server on Cloud Run]
    MCP --> FS[(Firestore)]
    MCP --> GH[GitHub API]
```

Gemini reads the question, decides which tools it needs and calls them, several at once when they do not depend on each other, until it can answer. The MCP server stores and lists deadlines in Firestore and reads the last pushes, commits and open issues of a repository from the GitHub API. Two local functions give today's date and split study hours over the week, with closer deadlines getting more hours. The UI shows every step live, from model thoughts to each tool call and result.

![Reasoning steps in the UI](docs/ui_steps.jpg)

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
gcloud auth application-default login
python mcp_server/server.py
```

Copy .env.example to .env and fill in your project, then start the UI in a second terminal with streamlit run app.py. Try "What is due this week? Plan 3 hours a day."

## Deploy to Google Cloud

Deploy the MCP server with gcloud run deploy campus-mcp --source mcp_server, put its URL into MCP_URL in .env and run python deploy.py to create the agent on Agent Engine. The script prints AGENT_ENGINE_ID, and with it in .env the UI talks to the deployed agent. The slides are in docs/.
