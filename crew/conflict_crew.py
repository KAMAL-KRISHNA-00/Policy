"""Read-only CrewAI workflow for ranking, checking, and planning conflict follow-up."""
import json
import os
from pathlib import Path

import requests
from crewai import Agent, Crew, Process, Task
from crewai.tools import tool
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))
API_BASE = os.getenv("POLICYCLASH_API_URL", "http://localhost:8000").rstrip("/")
HTTP_TIMEOUT = 10


@tool("List policy conflicts")
def list_conflicts() -> str:
    """Read all current conflicts from the local PolicyClash API."""
    try:
        response = requests.get(f"{API_BASE}/conflicts", timeout=HTTP_TIMEOUT)
        response.raise_for_status()
        return json.dumps(response.json())
    except requests.RequestException as exc:
        return f"API error: {type(exc).__name__}"


@tool("Get conflict details")
def get_conflict(conflict_id: str) -> str:
    """Read one conflict, its rule check, and its resolution from the local API."""
    try:
        response = requests.get(f"{API_BASE}/conflicts/{conflict_id}", timeout=HTTP_TIMEOUT)
        response.raise_for_status()
        return json.dumps(response.json())
    except requests.RequestException as exc:
        return f"API error: {type(exc).__name__}"


def build_crew() -> Crew:
    """Create three sequential agents; the model name is configured here as requested."""
    model = "groq/openai/gpt-oss-120b"
    analyst = Agent(
        role="Document Analyst", goal="Rank conflicts by potential harm to a claim using API evidence.",
        backstory="You assess only supplied conflict records and explain ranking from their severity and impact.",
        tools=[list_conflicts], llm=model, max_rpm=3, verbose=False,
    )
    checker = Agent(
        role="Rule Checker", goal="Identify applicable rules for the highest priority conflicts.",
        backstory='You use only conflict details returned by the API and cite each rule as [file, page]. Missing facts are "not found in the documents".',
        tools=[get_conflict], llm=model, max_rpm=3, verbose=False,
    )
    planner = Agent(
        role="Resolution Planner", goal="Create a practical prioritised action plan grounded in the conflict and rule evidence.",
        backstory='Never invent rules, contacts, deadlines or documents. Use "not found in the documents" when missing.',
        llm=model, max_rpm=3, verbose=False,
    )
    analyst_task = Task(
        description="Call the list conflicts tool to read every conflict. Rank conflicts from highest to lowest potential claim harm. Preserve conflict ids and explain each rank from the returned severity and impact; do not add facts.",
        expected_output="A ranked list of conflict ids, severity, claim impact, and concise evidence-based rationale.",
        agent=analyst,
    )
    checker_task = Task(
        description="Use the ranked analysis to select the top five conflicts (or all if fewer). Call the get conflict details tool for each. Report only rules and resolution facts present in the API response, with [file, page] citations. Mark missing fields exactly 'not found in the documents'.",
        expected_output="For each selected conflict: id, applicable rule or 'not found in the documents', rule explanation, and source page citations.",
        agent=checker,
        context=[analyst_task],
    )
    planner_task = Task(
        description="Write an action plan prioritised by claim risk, using the prior ranking and rule checks. Include ordered steps, who to contact, deadlines, and documents to prepare. Cite factual items [file, page]. For each missing field write 'not found in the documents'. Do not infer legal precedence.",
        expected_output="A Markdown action_plan.md with prioritised actions and explicit citations for every factual claim.",
        agent=planner,
        context=[analyst_task, checker_task],
        output_file="action_plan.md",
    )
    return Crew(agents=[analyst, checker, planner], tasks=[analyst_task, checker_task, planner_task],
                process=Process.sequential, verbose=False, max_rpm=3)


if __name__ == "__main__":
    result = build_crew().kickoff()
    print(result)
