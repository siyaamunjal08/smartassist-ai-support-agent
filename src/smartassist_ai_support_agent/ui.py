from __future__ import annotations

import os
from typing import Any

import streamlit as st

from smartassist_ai_support_agent.models import ChatMessage, ChatRequest
from smartassist_ai_support_agent.ui_client import ApiClient, ApiClientError


def main() -> None:
    st.set_page_config(page_title="SmartAssist", page_icon="💬", layout="wide")
    st.title("SmartAssist Support")
    st.caption("Grounded help with citations, tickets, and a local human-review queue.")
    _sidebar()
    client = ApiClient(_api_base_url())
    _status_badge(client)
    if "conversation_id" not in st.session_state:
        st.session_state.conversation_id = None
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if st.button("New chat / reset", use_container_width=True):
        st.session_state.conversation_id = None
        st.session_state.messages = []
        st.rerun()
    _render_history()
    prompt = st.chat_input("Ask about billing, account access, or product help…")
    if prompt:
        _submit_message(client, prompt)


def _sidebar() -> None:
    with st.sidebar:
        st.header("Session")
        st.text_input("Conversation ID", key="conversation_id_input", placeholder="Leave blank for a new chat")
        if st.button("Resume conversation", use_container_width=True):
            st.session_state.conversation_id = st.session_state.conversation_id_input.strip() or None
            st.rerun()
        st.divider()
        st.checkbox("I want a ticket", key="ticket_intent")
        st.checkbox("I consent to creating a ticket", key="ticket_consent")
        st.button("Ask for human help", key="escalate_now")


def _status_badge(client: ApiClient) -> None:
    try:
        health = client.get_health()
        st.success(f"Backend online: {health.get('status', 'ok')}")
    except ApiClientError:
        st.error("Backend offline. Check the API URL and start the FastAPI service.")


def _render_history() -> None:
    if not st.session_state.messages:
        st.info("Start a chat to see grounded answers, citations, and ticket references here.")
        return
    for item in st.session_state.messages:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
            for citation in item.get("citations", []):
                with st.expander(f"{citation['title']} — {citation.get('section', '')}"):
                    st.write(citation["snippet"])
            if item.get("ticket_id"):
                st.code(item["ticket_id"], language="text")
            if item.get("escalation_id"):
                st.info(f"Pending human review reference: {item['escalation_id']} ({item.get('escalation_status', 'pending_review')})")


def _submit_message(client: ApiClient, prompt: str) -> None:
    with st.spinner("Sending to SmartAssist…"):
        request = ChatRequest(
            conversation_id=st.session_state.conversation_id,
            messages=[ChatMessage(role="user", content=prompt)],
            ticket_intent=bool(st.session_state.get("ticket_intent", False)),
            ticket_consent=bool(st.session_state.get("ticket_consent", False)),
        )
        if st.session_state.get("escalate_now"):
            request.ticket_intent = False
        try:
            response = client.post_chat(request)
        except ApiClientError:
            st.error("SmartAssist is temporarily unavailable.")
            return
    st.session_state.conversation_id = response.get("conversation_id") or st.session_state.conversation_id
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.session_state.messages.append({
        "role": "assistant",
        "content": response.get("answer", ""),
        "citations": [c for c in response.get("citations", []) or []],
        "ticket_id": response.get("ticket_id"),
        "escalation_id": response.get("escalation_id"),
        "escalation_status": response.get("escalation_status"),
    })
    st.rerun()


def _api_base_url() -> str:
    return os.getenv("SMARTASSIST_API_URL", "http://127.0.0.1:8000")


if __name__ == "__main__":
    main()
