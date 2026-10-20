import os
from datetime import date, timedelta

from google.adk.agents import Agent
from google.adk.models import Gemini
from google.adk.planners import BuiltInPlanner
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
from google.genai import types
from pydantic import BaseModel

INSTRUCTION = """You are CampusPulse, an assistant that helps students manage coursework.
Work step by step and use tools instead of guessing:
1. Call today before any date calculation.
2. Use list_deadlines to read deadlines and add_deadline to save new ones.
3. Use github_repo_status to check an assignment repository given as owner/name.
4. Use plan_week with the deadlines from list_deadlines to build a weekly study plan.
Answer briefly in the user's language. Point out overdue deadlines and repositories without recent commits."""


class Deadline(BaseModel):
    course: str
    title: str
    due_date: str


def today() -> str:
    """Return today's date as YYYY-MM-DD. Call it before any date calculation."""
    return date.today().isoformat()


def plan_week(deadlines: list[Deadline], hours_per_day: int = 3) -> list[dict]:
    """Split study hours over the next 7 days. Closer deadlines get more hours. Pass deadlines from list_deadlines."""
    items = [Deadline.model_validate(d) for d in deadlines]
    start = date.today()
    plan = []
    for offset in range(7):
        day = start + timedelta(days=offset)
        open_items = sorted((d for d in items if date.fromisoformat(d.due_date) >= day), key=lambda d: d.due_date)[:2]
        weights = [1 / ((date.fromisoformat(d.due_date) - day).days + 1) for d in open_items]
        plan.append({
            "date": day.isoformat(),
            "tasks": [
                {"course": d.course, "title": d.title, "hours": round(hours_per_day * w / sum(weights) * 2) / 2}
                for d, w in zip(open_items, weights)
            ],
        })
    return plan


root_agent = Agent(
    name="campuspulse",
    model=Gemini(model=os.getenv("MODEL", "gemini-3.5-flash"), client_kwargs={"location": "global"}),
    description="Student assistant for deadlines, weekly plans and GitHub assignment repositories.",
    instruction=INSTRUCTION,
    tools=[
        today,
        plan_week,
        McpToolset(connection_params=StreamableHTTPConnectionParams(url=os.getenv("MCP_URL", "http://localhost:8080/mcp"))),
    ],
    planner=BuiltInPlanner(thinking_config=types.ThinkingConfig(include_thoughts=True, thinking_level=types.ThinkingLevel.MEDIUM)),
)
