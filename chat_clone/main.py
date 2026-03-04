import dotenv

dotenv.load_dotenv()
from openai import AsyncOpenAI
import asyncio
import threading
import streamlit as st
from streamlit.runtime.scriptrunner import get_script_run_ctx, add_script_run_ctx
from agents import Agent, Runner, SQLiteSession, WebSearchTool, FileSearchTool

async_client = AsyncOpenAI()

VECTOR_STORE_ID = "vs_69a82ddb2800819181847de1394cdaf8"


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
- Track their progress over time by referencing their uploaded goals and diary entries

You have access to the following tools:
    - Web Search Tool: Use this to find relevant motivational content, research-backed advice, or current self-improvement strategies when needed.
    - File Search Tool: Use this tool when the user asks about their personal goals, diary entries, or progress. Always search uploaded files first to give personalized advice based on their actual goals and history.

Always be supportive, empathetic, and action-oriented. Reference the user's specific goals and past entries when giving advice. End your responses with a concrete next step or reflection question when appropriate.
""",
    tools=[
        WebSearchTool(),
        FileSearchTool(
            vector_store_ids=[VECTOR_STORE_ID],
            max_num_results=3,
        ),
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
                    st.write(message["content"][0]["text"].replace("$", "\\$"))
        if "type" in message:
            if message["type"] == "web_search_call":
                with st.chat_message("ai"):
                    st.write("🔍 Searched the web...")
            elif message["type"] == "file_search_call":
                with st.chat_message("ai"):
                    st.write("🗂️ Searched your files...")


async_run(paint_history())


def update_status(status_container, event_type):
    status_messages = {
        "response.web_search_call.in_progress": ("🔍 Searching the web...", "running"),
        "response.web_search_call.searching": ("🔍 Searching...", "running"),
        "response.web_search_call.completed": ("✅ Web search completed.", "complete"),
        "response.file_search_call.in_progress": ("🗂️ Searching your files...", "running"),
        "response.file_search_call.searching": ("🗂️ Searching...", "running"),
        "response.file_search_call.completed": ("✅ File search completed.", "complete"),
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
                    text_placeholder.write(response.replace("$", "\\$"))


prompt = st.chat_input(
    "Tell me about your goals, challenges, or anything on your mind!",
    accept_file=True,
    file_type=["txt", "pdf"],
)

async def upload_file(file_name, file_content, status):
    uploaded_file = await async_client.files.create(
        file=(file_name, file_content),
        purpose="user_data",
    )
    status.update(label="⏳ Attaching file...")
    await async_client.vector_stores.files.create(
        vector_store_id=VECTOR_STORE_ID,
        file_id=uploaded_file.id,
    )
    status.update(label="✅ File uploaded", state="complete")


if prompt:
    for file in prompt.files:
        if file.type.startswith("text/") or file.type == "application/pdf":
            with st.chat_message("ai"):
                with st.status("⏳ Uploading file...") as status:
                    async_run(upload_file(file.name, file.getvalue(), status))

    if prompt.text:
        with st.chat_message("human"):
            st.write(prompt.text)
        async_run(run_agent(prompt.text))

with st.sidebar:
    st.header("🌱 Life Coach")
    st.write("Your personal AI life coach — upload your goals and diary entries for personalized advice.")
    reset = st.button("Reset conversation")
    if reset:
        async_run(session.clear_session())
        st.rerun()
