# ui.py
import os, streamlit as st
from src.agent_loop import AgentState, run_iteration

st.set_page_config(page_title="LLM Agent Sandbox Demo", layout="wide")

st.title("🔁 LLM Agent → Code → Sandbox → Results")
st.caption("Demo: model writes Python, we run it in a sandbox, show results, and optionally re-run.")

with st.sidebar:
    st.header("Settings")
    provider = st.selectbox("Provider", ["openai", "gemini"], index=0)
    model = st.text_input("Model ID", value="gpt-4o-mini" if provider=="openai" else "gemini-1.5-flash")
    st.info("Set OPENAI_API_KEY or GEMINI_API_KEY in the environment (see README).")
    os.environ["PROVIDER"] = provider
    os.environ["MODEL_ID"] = model

if "state" not in st.session_state:
    st.session_state["state"] = AgentState()

state = st.session_state["state"]

task = st.text_area("Enter your task", height=120, placeholder="e.g., Generate code to simulate a 2D random walk for 1000 steps and print the final displacement.")
col1, col2 = st.columns([1,1])

run_clicked = col1.button("▶️ Run")
rerun_clicked = col2.button("🔁 Re-run with new context")

log_area = st.empty()

def show_result(reasoning, result):
    st.subheader("Agent Reasoning")
    st.write(reasoning)

    st.subheader("Generated Code")
    st.code(state.last_code, language="python")

    st.subheader("Sandbox Result")
    st.write(f"**Return code:** {result.returncode} | **Timed out:** {result.timed_out}")
    st.text_area("Stdout", result.stdout, height=160)
    st.text_area("Stderr", result.stderr, height=160)

if run_clicked and task.strip():
    out = run_iteration(state, task.strip())
    show_result(out["reasoning"], out["result"])
    st.success(out["ask_user"])

elif rerun_clicked and task.strip():
    # Treat "rerun" as user approval; append a hint to the transcript
    state.transcript.append({"role":"user", "content": "You may refine your approach and try again using the prior output as context."})
    out = run_iteration(state, task.strip())
    show_result(out["reasoning"], out["result"])
    st.success(out["ask_user"])

elif state.last_result is not None:
    show_result("Last run", state.last_result)
    st.info("Adjust your task and click Run, or click Re-run to iterate.")
else:
    st.info("Enter a task and click Run to begin.")
