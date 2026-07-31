import streamlit as st

from logic import chatbot

st.set_page_config(page_title="AI Companion - LoreQ AI", page_icon="💬")
st.title("💬 AI Reading Companion")
st.caption(
    "Chat about your books — explain chapters, compare stories, discuss endings, "
    "spot literary devices."
)

if not chatbot.is_configured():
    st.warning(
        "No Groq API key found. Add `GROQ_API_KEY` to your `.env` file "
        "(see `.env.example`) to enable this chat."
    )

if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []

for msg in st.session_state.chat_messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Ask about a book...")
if prompt:
    st.session_state.chat_messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            reply = chatbot.send_message(st.session_state.chat_messages)
        st.markdown(reply)
    st.session_state.chat_messages.append({"role": "assistant", "content": reply})
