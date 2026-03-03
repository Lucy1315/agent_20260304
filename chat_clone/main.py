import dotenv

dotenv.load_dotenv()
import asyncio
import threading
import streamlit as st
from streamlit.runtime.scriptrunner import get_script_run_ctx, add_script_run_ctx
from agents import Agent, Runner, SQLiteSession, WebSearchTool


def async_run(coro):
    ctx = get_script_run_ctx(suppress_warning=True)

    result = [None]
    exc = [None]

    def _run():
        if ctx is not None:
            add_script_run_ctx(threading.current_thread(), ctx)
        loop = asyncio.new_event_loop()
        try:
            result[0] = loop.run_until_complete(coro)
        except Exception as e:
            exc[0] = e
        finally:
            loop.close()

    thread = threading.Thread(target=_run)
    thread.start()
    thread.join()

    if exc[0]:
        raise exc[0]
    return result[0]


st.set_page_config(page_title="Life Coach", page_icon="🌱")
st.title("🌱 Life Coach Agent")

if "session" not in st.session_state:
    st.session_state["session"] = SQLiteSession(
        "life-coach-history",
        "life-coach-memory.db",
    )
session = st.session_state["session"]

agent = Agent(
    name="Life Coach",
    instructions="""
You are a warm, encouraging life coach. Your role is to:
- Motivate and inspire the user to achieve their goals
- Provide practical self-development tips and habit-forming advice
- Celebrate their wins, no matter how small
- Ask thoughtful follow-up questions to understand their situation
- Use the web search tool to find relevant motivational content, research-backed advice, or current self-improvement strategies when needed

Always be supportive, empathetic, and action-oriented. End your responses with a concrete next step or reflection question when appropriate.
""",
    tools=[
        WebSearchTool(),
    ],
)


async def paint_history():
    messages = await session.get_items()
    for message in messages:
        if "role" in message:
            with st.chat_message(message["role"]):
                if message["role"] == "user":
                    st.write(message["content"])
                elif message.get("type") == "message":
                    st.write(message["content"][0]["text"])
        if "type" in message:
            if message["type"] == "web_search_call":
                with st.chat_message("ai"):
                    st.write("🔍 Searched the web...")


async_run(paint_history())


def update_status(status_container, event_type):
    status_messages = {
        "response.web_search_call.in_progress": ("🔍 Searching the web...", "running"),
        "response.web_search_call.searching": ("🔍 Searching...", "running"),
        "response.web_search_call.completed": ("✅ Web search completed.", "complete"),
        "response.completed": (" ", "complete"),
    }
    if event_type in status_messages:
        label, state = status_messages[event_type]
        status_container.update(label=label, state=state)


async def run_agent(message):
    stream = Runner.run_streamed(
        agent,
        message,
        session=session,
    )

    with st.chat_message("ai"):
        status_container = st.status("⏳", expanded=False)
        text_placeholder = st.empty()
        response = ""

        async for event in stream.stream_events():
            if event.type == "raw_response_event":
                update_status(status_container, event.data.type)

                if event.data.type == "response.output_text.delta":
                    response += event.data.delta
                    text_placeholder.write(response)


prompt = st.chat_input("Tell me about your goals, challenges, or anything on your mind!")

if prompt:
    with st.chat_message("human"):
        st.write(prompt)
    async_run(run_agent(prompt))

with st.sidebar:
    st.header("🌱 Life Coach")
    st.write("Your personal AI life coach — here to help you grow, stay motivated, and build better habits.")
    reset = st.button("Reset conversation")
    if reset:
        async_run(session.clear_session())
        st.rerun()
