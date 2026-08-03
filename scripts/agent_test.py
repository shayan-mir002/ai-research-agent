import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent import research

q = "What are the main challenges of building RAG systems at scale?"
print(">> researching:", q)
res = research(q)
print("SUB_QUESTIONS:", res["sub_questions"])
print("TOOL_CALLS:", [(t["tool"], list(t["args"].values())[0]) for t in res["tool_calls"]])
print("FINAL_ANSWER:")
print(res["answer"][:1500])
