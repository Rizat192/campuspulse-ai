import json
import os
import uuid

import streamlit as st
import vertexai
from dotenv import load_dotenv
from google.genai import types

load_dotenv()

USER_ID = "student"


class LocalAgent:
    def __init__(self):
        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService

        from campus_agent.agent import root_agent

        self.runner = Runner(
            agent=root_agent,
            app_name="campuspulse",
            session_service=InMemorySessionService(),
            auto_create_session=True,
        )

    def create_session(self, user_id):
        return {"id": uuid.uuid4().hex}

    def stream_query(self, user_id, session_id, message):
        content = types.Content(role="user", parts=[types.Part(text=message)])
        for event in self.runner.run(user_id=user_id, session_id=session_id, new_message=content):
            yield event.model_dump(mode="json", exclude_none=True)


@st.cache_resource
def load_agent():
    if os.getenv("AGENT_ENGINE_ID"):
        client = vertexai.Client(project=os.environ["GOOGLE_CLOUD_PROJECT"], location=os.environ["GOOGLE_CLOUD_LOCATION"])
        return client.agent_engines.get(name=os.environ["AGENT_ENGINE_ID"])
    return LocalAgent()


def to_step(part):
    if part.get("thought"):
        return "Thought", "", part.get("text", "")
    if "function_call" in part:
        return "Tool call", part["function_call"]["name"], part["function_call"].get("args", {})
    if "function_response" in part:
        response = part["function_response"].get("response", {})
        return "Tool result", part["function_response"]["name"], response.get("structuredContent", response)
    return None


def show_step(container, step):
    kind, name, data = step
    if kind == "Thought":
        container.markdown("**Thought**")
        container.caption(data)
    elif kind == "Tool call":
        container.markdown(f"**Tool call** `{name}` `{json.dumps(data, ensure_ascii=False)}`")
    else:
        container.markdown(f"**Tool result** `{name}`")
        container.json(data, expanded=False)


st.set_page_config(page_title="CampusPulse AI")
st.title("CampusPulse AI")
st.caption("Agent Engine: " + os.getenv("AGENT_ENGINE_ID", "local mode"))

agent = load_agent()

if "session_id" not in st.session_state:
    st.session_state.session_id = agent.create_session(user_id=USER_ID)["id"]
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg["steps"]:
            with st.expander(f"Reasoning loop: {len(msg['steps'])} steps"):
                for step in msg["steps"]:
                    show_step(st, step)
        st.markdown(msg["text"])

if prompt := st.chat_input("Ask about deadlines, your week or an assignment repo"):
    st.session_state.messages.append({"role": "user", "text": prompt, "steps": []})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        status = st.status("Agent is thinking", expanded=True)
        steps, answer = [], ""
        for event in agent.stream_query(user_id=USER_ID, session_id=st.session_state.session_id, message=prompt):
            for part in (event.get("content") or {}).get("parts") or []:
                step = to_step(part)
                if step:
                    steps.append(step)
                    show_step(status, step)
                    status.update(label=f"Step {len(steps)}: {step[0]} {step[1]}".strip(), expanded=True)
                else:
                    answer += part.get("text", "")
        status.update(label=f"Reasoning loop: {len(steps)} steps", state="complete", expanded=True)
        st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "text": answer, "steps": steps})
