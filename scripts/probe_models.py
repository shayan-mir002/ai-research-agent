import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import openai
from app.config import settings
from app.llm import get_client

models = [
    "gpt-5-mini",
    "nvidia/nemotron-nano-12b-v2-vl",
    "google/gemma-3-12b-it",
    "meta/llama-3.3-70b-instruct",
    "mistralai/mistral-small-4-119b-2603",
    "qwen/qwen3.5-122b-a10b",
    "01-ai/yi-large",
    "kimi-k2.5",
    "gemma-4-26b",
    "deepseek-ai/deepseek-v4-flash",
]

tools = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the web",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    }
]

client = get_client()

for m in models:
    try:
        resp = client.chat.completions.create(
            model=m,
            messages=[{"role": "user", "content": "Use the web_search tool to search for 'RAG 2026'"}],
            tools=tools,
            tool_choice="auto",
            temperature=0,
            max_tokens=200,
        )
        msg = resp.choices[0].message
        has_tool = bool(getattr(msg, "tool_calls", None))
        content = (msg.content or "").strip().replace("\n", " ")[:40]
        tc_name = msg.tool_calls[0].function.name if has_tool else "-"
        tc_args = msg.tool_calls[0].function.arguments[:40] if has_tool else "-"
        print(f"OK   {m} | tool_calls={has_tool} ({tc_name}) args={tc_args} | content='{content}'")
    except Exception as e:
        emsg = str(e)
        if "eol" in emsg or "end of life" in emsg or "overloaded" in emsg or "429" in emsg or "limit" in emsg.lower():
            print(f"FAIL {m} | {emsg[:90]}")
        else:
            print(f"ERR  {m} | {emsg[:90]}")
