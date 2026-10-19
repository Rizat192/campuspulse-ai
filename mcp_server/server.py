import json
import os
from datetime import date

import httpx
from fastmcp import FastMCP

mcp = FastMCP("campus-mcp")

USE_FIRESTORE = os.getenv("USE_FIRESTORE") == "1"
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deadlines.json")

if USE_FIRESTORE:
    from google.cloud import firestore

    collection = firestore.Client().collection("deadlines")


def _read() -> list[dict]:
    if USE_FIRESTORE:
        return [doc.to_dict() for doc in collection.stream()]
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)


def _save(item: dict) -> None:
    if USE_FIRESTORE:
        collection.add(item)
        return
    items = _read() + [item]
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)


@mcp.tool
def add_deadline(course: str, title: str, due_date: str) -> dict:
    """Save a new assignment deadline for a course. due_date must be YYYY-MM-DD."""
    date.fromisoformat(due_date)
    item = {"course": course, "title": title, "due_date": due_date}
    _save(item)
    return {"saved": item}


@mcp.tool
def list_deadlines(course: str = "") -> list[dict]:
    """List saved deadlines sorted by due date. Pass course to filter, or empty string for all courses."""
    items = [i for i in _read() if not course or i["course"].lower() == course.lower()]
    return sorted(items, key=lambda i: i["due_date"])


@mcp.tool
def github_repo_status(repo: str) -> dict:
    """Check a GitHub assignment repository given as owner/name: last push time, last 3 commits and open issues."""
    headers = {"Accept": "application/vnd.github+json"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with httpx.Client(base_url="https://api.github.com", headers=headers, timeout=10, follow_redirects=True) as gh:
        info = gh.get(f"/repos/{repo}")
        if info.status_code != 200:
            return {"error": f"GitHub returned {info.status_code} for {repo}"}
        commits = gh.get(f"/repos/{repo}/commits", params={"per_page": 3})
        issues = gh.get(f"/repos/{repo}/issues", params={"state": "open", "per_page": 30})
    return {
        "repo": repo,
        "pushed_at": info.json()["pushed_at"],
        "last_commits": [
            {"date": c["commit"]["author"]["date"], "message": c["commit"]["message"].splitlines()[0]}
            for c in (commits.json() if commits.status_code == 200 else [])
        ],
        "open_issues": [
            i["title"] for i in (issues.json() if issues.status_code == 200 else []) if "pull_request" not in i
        ][:5],
    }


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
