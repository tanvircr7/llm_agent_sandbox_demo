# src/agent_loop.py
from __future__ import annotations
import os, json, re
from dataclasses import dataclass, field
from typing import List, Literal, Optional
from pydantic import BaseModel
from .sandbox import run_code_in_sandbox, SandboxResult

# ---- LLM Clients (OpenAI and Gemini) ---------------------------------------

class OpenAIClient:
    def __init__(self, model: str = "gpt-4o-mini"):
        from openai import OpenAI
        self.client = OpenAI()
        self.model = model

    def complete(self, messages: list[dict], response_format: Optional[dict]=None) -> str:
        # Using Chat Completions with JSON mode if requested
        kwargs = {}
        if response_format == {"type": "json_object"}:
            kwargs["response_format"] = response_format
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            **kwargs
        )
        return resp.choices[0].message.content

class GeminiClient:
    def __init__(self, model: str = "gemini-1.5-flash"):
        import google.generativeai as genai
        genai.configure(api_key=os.environ["GEMINI_API_KEY"])
        self.model = genai.GenerativeModel(model)

    def complete(self, messages: list[dict], response_format: Optional[dict]=None) -> str:
        # Convert ChatML style to a single prompt
        parts = []
        for m in messages:
            role = m.get("role","user")
            content = m.get("content","")
            parts.append(f"{role.upper()}: {content}")
        prompt = "\n\n".join(parts) + "\n\nASSISTANT:"
        out = self.model.generate_content(prompt)
        return out.text

def make_llm():
    provider = os.getenv("PROVIDER", "openai").lower()
    if provider == "gemini":
        return GeminiClient(os.getenv("MODEL_ID", "gemini-1.5-flash"))
    else:
        # default openai
        return OpenAIClient(os.getenv("MODEL_ID", "gpt-4o-mini"))

# ---- Agent Schema ----------------------------------------------------------

class Plan(BaseModel):
    reasoning: str
    code: str
    ask_user: str

SYSTEM_PROMPT = """You are a careful coding agent.
Given the conversation so far and the user's task, you will:
1) Write a short 'reasoning' summary of your approach (concise, no secrets).
2) Return a Python code snippet in a single file that solves the step you propose.
   - The code MUST be self-contained, using only the standard library.
   - If you need data, synthesize small examples in code.
   - Print results to stdout for the user to see.
3) Ask a short follow-up question in 'ask_user' for whether to refine/re-run.

Return ONLY valid JSON with keys: reasoning, code, ask_user.
"""

def llm_plan(user_task: str, transcript: List[dict]) -> Plan:
    llm = make_llm()
    messages = [{"role":"system", "content": SYSTEM_PROMPT}] + transcript + [
        {"role":"user", "content": f"Task: {user_task}\nReturn JSON only."}
    ]

    # Try JSON mode when available (OpenAI)
    try:
        content = llm.complete(messages, response_format={"type":"json_object"})
    except Exception:
        content = llm.complete(messages, response_format=None)

    # Extract JSON if model added prose around it
    json_match = re.search(r"\{.*\}", content, flags=re.DOTALL)
    if json_match:
        content = json_match.group(0)

    data = json.loads(content)
    return Plan(**data)

@dataclass
class AgentState:
    transcript: List[dict] = field(default_factory=list)
    last_code: str = ""
    last_result: Optional[SandboxResult] = None
    step: int = 0

def run_iteration(state: AgentState, user_task: str) -> dict:
    plan = llm_plan(user_task, state.transcript)
    state.last_code = plan.code
    # Execute in sandbox --------------------------------------------------------
    result = run_code_in_sandbox(plan.code, timeout_sec=8, mem_mb=256)
    state.last_result = result
    state.step += 1
    # Append to transcript--------------------------------------------------------=
    summary = f"Ran step {state.step}. Return code: {result.returncode}. Stdout:\n{result.stdout}\nStderr:\n{result.stderr}"
    state.transcript.append({"role":"assistant", "content": f"Reasoning: {plan.reasoning}\n{summary}"})
    return {"reasoning": plan.reasoning, "ask_user": plan.ask_user, "result": result}
