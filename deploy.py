import os
from importlib.metadata import version

import vertexai
from dotenv import load_dotenv

load_dotenv()

from vertexai.agent_engines import AdkApp

from campus_agent.agent import root_agent

PROJECT = os.environ["GOOGLE_CLOUD_PROJECT"]
LOCATION = os.environ["GOOGLE_CLOUD_LOCATION"]

vertexai.init(project=PROJECT, location=LOCATION)
client = vertexai.Client(project=PROJECT, location=LOCATION)

remote_agent = client.agent_engines.create(
    agent=AdkApp(agent=root_agent),
    config={
        "display_name": "CampusPulse AI",
        "description": "Student assistant with MCP tools for deadlines and GitHub repos.",
        "requirements": [
            f"google-cloud-aiplatform[agent_engines,adk]=={version('google-cloud-aiplatform')}",
            f"google-adk[mcp]=={version('google-adk')}",
            f"mcp=={version('mcp')}",
            f"pydantic=={version('pydantic')}",
            f"cloudpickle=={version('cloudpickle')}",
        ],
        "extra_packages": ["campus_agent"],
        "staging_bucket": os.environ["STAGING_BUCKET"],
        "env_vars": {"MCP_URL": os.environ["MCP_URL"], "MODEL": os.getenv("MODEL", "gemini-3.5-flash")},
    },
)

print("AGENT_ENGINE_ID=" + remote_agent.api_resource.name)
