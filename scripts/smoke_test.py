import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ingest import chunk_document, fetch_document
from app.store import get_store
from app.generate import answer
from app.agent import research

url = "https://en.wikipedia.org/wiki/Retrieval-augmented_generation"
print(">> fetching", url)
doc = fetch_document(url)
chunks = chunk_document(doc)
print(f">> extracted {len(doc.text)} chars, {len(chunks)} chunks")
store = get_store()
n = store.add_documents(chunks)
print(f">> stored {n} new chunks, total {store.count()}")

print(">> asking grounded question...")
res = answer("What is RAG and how does it reduce hallucination?")
print("ANSWER:", res["answer"][:600])
print("SOURCES:", res["sources"][:300])

print(">> running research agent...")
res2 = research("List the main evaluation metrics for RAG systems")
print("SUB_Q:", res2["sub_questions"])
print("TOOLS:", [t["tool"] for t in res2["tool_calls"]])
print("FINAL:", res2["answer"][:600])
