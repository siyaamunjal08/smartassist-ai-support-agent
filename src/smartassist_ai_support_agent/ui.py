from __future__ import annotations

import os
from typing import Any

import streamlit as st

from smartassist_ai_support_agent.models import ChatMessage, ChatRequest
from smartassist_ai_support_agent.ui_client import ApiClient, ApiClientError


def main() -> None:
    st.set_page_config(page_title="SmartAssist", page_icon="💬", layout="wide")
    _inject_styles()
    st.markdown(
        "<div class='hero'><div><div class='eyebrow'>SmartAssist</div><h1>Customer support that stays grounded.</h1><p>Ask questions, review citations, create tickets only when you explicitly allow it, and request human review when needed.</p></div><div class='status-chip'>Local-first demo</div></div>",
        unsafe_allow_html=True,
    )
    _ensure_state()
    client = ApiClient(_api_base_url())
    _status_badge(client)
    _sidebar(client)
    st.button("New chat / reset", use_container_width=True, on_click=_reset_chat)
    _render_history()
    prompt = st.chat_input("Ask about billing, account access, or product help…")
    if prompt:
        _submit_message(client, prompt)


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp, [data-testid="stAppViewContainer"] { background: linear-gradient(180deg, #f8fafc 0%, #eef2ff 100%); }
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div { background:#f8fafc !important; color:#0f172a !important; }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"], [data-testid="stSidebar"] label, [data-testid="stSidebar"] p, [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 { color:#0f172a !important; }
        .hero, .panel { background: rgba(255,255,255,0.92); border: 1px solid #dbe4ff; box-shadow: 0 10px 30px rgba(15,23,42,0.06); }
        .hero { display:flex; justify-content:space-between; gap:1rem; padding:1.25rem 1.5rem; border-radius:1rem; margin-bottom:1rem; }
        .hero h1, div[data-testid="stMarkdownContainer"] .hero h1 { color:#0f172a !important; font-size:2rem; font-weight:800; line-height:1.2; margin:0.1rem 0 0.35rem; }
        .hero p { color:#475569; margin:0; max-width:68ch; }
        .eyebrow { text-transform:uppercase; letter-spacing:0.12em; font-size:0.78rem; color:#4f46e5; font-weight:700; }
        .status-chip { align-self:flex-start; padding:0.5rem 0.75rem; border-radius:999px; background:#eef2ff; color:#3730a3; font-weight:600; }
        .panel { border-radius:1rem; padding:1rem; margin-bottom:1rem; }
        .citation-card { border:1px solid #dbe4ff; border-radius:0.9rem; padding:0.8rem 0.9rem; margin-top:0.5rem; background:#f8fbff; }
        .muted { color:#64748b; font-size:0.95rem; }
        .bubble-user { background:#4338ca; color:white; padding:0.9rem 1rem; border-radius:1rem 1rem 0.25rem 1rem; display:inline-block; max-width:85%; }
        .bubble-assistant { background:white; border:1px solid #dbe4ff; padding:0.9rem 1rem; border-radius:1rem 1rem 1rem 0.25rem; display:inline-block; max-width:85%; }
        @media (max-width: 700px) {.hero { flex-direction:column; } .hero h1 { font-size:1.65rem; } .bubble-user,.bubble-assistant{max-width:100%;}}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _ensure_state() -> None:
    st.session_state.setdefault("conversation_id", None)
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("ticket_intent", False)
    st.session_state.setdefault("ticket_consent", False)
    st.session_state.setdefault("status_query", "")
    st.session_state.setdefault("escalation_consumed", False)
    st.session_state.setdefault("escalation_pending", None)


def _sidebar(client: ApiClient) -> None:
    with st.sidebar:
        st.markdown("<div class='panel'>", unsafe_allow_html=True)
        st.subheader("Conversation")
        st.text_input(
            "Conversation ID",
            key="conversation_id_input",
            placeholder="Leave blank for a new chat",
        )
        cols = st.columns(2)
        if cols[0].button("Resume", use_container_width=True):
            st.session_state.conversation_id = (
                st.session_state.conversation_id_input.strip() or None
            )
            st.session_state.escalation_consumed = False
            st.rerun()
        cols[1].button("Reset", use_container_width=True, on_click=_reset_chat)
        st.caption("Conversation ID is stable in session state and can be copied here.")
        st.divider()
        st.subheader("Ticket controls")
        st.checkbox("I want a ticket", key="ticket_intent")
        st.checkbox("I consent to creating a ticket", key="ticket_consent")
        st.text_input(
            "Look up ticket ID", key="status_query", placeholder="Enter a ticket ID"
        )
        if st.button("Check ticket status", use_container_width=True):
            _check_ticket(client)
        if st.button("Ask for human help", use_container_width=True):
            _ask_for_human_help(client)
        st.caption(
            "Tickets and human-review requests are only sent after you explicitly enable the controls above."
        )
        st.markdown("</div>", unsafe_allow_html=True)


def _status_badge(client: ApiClient) -> None:
    try:
        health = client.get_health()
        st.success(f"Backend online · {health.get('status', 'ok')}")
    except ApiClientError:
        st.error(
            "Backend offline. Start the FastAPI service or update SMARTASSIST_API_URL."
        )


def _render_history() -> None:
    st.markdown("<div class='panel'>", unsafe_allow_html=True)
    if not st.session_state.messages:
        st.info(
            "Start a conversation to see grounded answers, citations, tickets, and escalation status."
        )
        st.markdown(
            "<div class='muted'>Tip: Use <strong>Resume</strong> with a conversation ID to continue an existing chat.</div>",
            unsafe_allow_html=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)
        return
    for item in st.session_state.messages:
        with st.chat_message(item["role"]):
            bubble = "bubble-user" if item["role"] == "user" else "bubble-assistant"
            st.markdown(
                f"<div class='{bubble}'>{item['content']}</div>", unsafe_allow_html=True
            )
            for citation in item.get("citations", []):
                with st.expander(
                    f"{citation['title']} — {citation.get('section', '')}"
                ):
                    st.write(citation.get("snippet", ""))
            if item.get("ticket_id"):
                st.code(item["ticket_id"], language="text")
            if item.get("escalation_id"):
                st.info(
                    f"Pending human review reference: {item['escalation_id']} ({item.get('escalation_status', 'pending_review')})"
                )
    st.markdown("</div>", unsafe_allow_html=True)


def _submit_message(client: ApiClient, prompt: str) -> None:
    with st.spinner("Sending to SmartAssist…"):
        request = ChatRequest(
            conversation_id=st.session_state.conversation_id,
            messages=[ChatMessage(role="user", content=prompt)],
            ticket_intent=bool(st.session_state.get("ticket_intent", False)),
            ticket_consent=bool(st.session_state.get("ticket_consent", False)),
        )
        try:
            response = client.post_chat(request)
        except ApiClientError:
            st.error("SmartAssist is temporarily unavailable.")
            return
    _append_response(prompt, response)
    st.rerun()


def _check_ticket(client: ApiClient) -> None:
    ticket_id = st.session_state.status_query.strip()
    if not ticket_id:
        st.warning("Enter a ticket ID first.")
        return
    try:
        ticket = client.get_ticket(ticket_id)
    except ApiClientError as exc:
        if exc.status_code == 404:
            st.warning("That ticket was not found.")
        else:
            st.error("Ticket status is temporarily unavailable.")
        return
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": ticket["summary"],
            "citations": [],
            "ticket_id": ticket["ticket_id"],
        }
    )
    st.rerun()


def _ask_for_human_help(client: ApiClient) -> None:
    if st.session_state.escalation_consumed:
        st.info("This conversation is already pending human review.")
        return
    prompt = "I need human help with this case."
    request = ChatRequest(
        conversation_id=st.session_state.conversation_id,
        messages=[ChatMessage(role="user", content=prompt)],
        ticket_intent=False,
        ticket_consent=False,
    )
    try:
        response = client.post_chat(request)
    except ApiClientError:
        st.error("SmartAssist is temporarily unavailable.")
        return
    _append_response(prompt, response)
    st.session_state.escalation_consumed = True
    st.session_state.escalation_pending = {
        "escalation_id": response.get("escalation_id"),
        "escalation_status": response.get("escalation_status"),
    }
    st.rerun()


def _append_response(prompt: str, response: dict[str, Any]) -> None:
    st.session_state.conversation_id = (
        response.get("conversation_id") or st.session_state.conversation_id
    )
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": response.get("answer", ""),
            "citations": response.get("citations", []) or [],
            "ticket_id": response.get("ticket_id"),
            "escalation_id": response.get("escalation_id"),
            "escalation_status": response.get("escalation_status"),
        }
    )


def _api_base_url() -> str:
    return os.getenv("SMARTASSIST_API_URL", "http://127.0.0.1:8000")


def _reset_chat() -> None:
    st.session_state.conversation_id = None
    st.session_state.conversation_id_input = ""
    st.session_state.messages = []
    st.session_state.ticket_intent = False
    st.session_state.ticket_consent = False
    st.session_state.status_query = ""
    st.session_state.escalation_consumed = False
    st.session_state.escalation_pending = None


if __name__ == "__main__":
    main()
