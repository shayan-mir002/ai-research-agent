from __future__ import annotations

import json
import sys
from pathlib import Path

import typer
from rich.console import Console

from .agent import research
from .config import settings
from .generate import answer
from .ingest import chunk_document, fetch_document
from .store import get_store

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

app = typer.Typer(help="AI Research Agent with RAG (web sources).")
console = Console()


@app.command()
def ingest(urls: list[str], file: Path | None = None):
    """Ingest web pages into the knowledge base (from CLI args or a file of URLs)."""
    settings.ensure_dirs()
    if file:
        urls = [u.strip() for u in file.read_text().splitlines() if u.strip()]
    if not urls:
        console.print("[red]No URLs given.[/red]")
        raise typer.Exit(1)
    store = get_store()
    total = 0
    for url in urls:
        try:
            with console.status(f"Fetching {url}..."):
                doc = fetch_document(url)
                chunks = chunk_document(doc)
                n = store.add_documents(chunks)
            console.print(f"  [green]✓[/green] {doc.title}  ({n} new chunks)")
            total += n
        except Exception as e:
            console.print(f"  [red]✗[/red] {url}: {e}")
    console.print(f"\n[bold]Ingested {total} new chunks. Total in store: {store.count()}[/bold]")


@app.command()
def ask(question: str, top_k: int | None = None):
    """Ask a grounded RAG question over the ingested knowledge base."""
    result = answer(question, top_k=top_k)
    console.print(result["answer"])
    console.print("\n[bold]Sources:[/bold]")
    console.print(result["sources"])


@app.command()
def research_cmd(question: str):
    """Run the full agent loop: plan, search the web, fetch, synthesize."""
    with console.status("Researching..."):
        result = research(question)
    console.print(result["answer"])
    if result["tool_calls"]:
        console.print("\n[bold]Agent actions:[/bold]")
        for c in result["tool_calls"]:
            console.print(f"  - {c['tool']}({json.dumps(c['args'])})")


@app.command()
def sources():
    """List ingested sources."""
    store = get_store()
    for s in store.sources():
        console.print(f"[{s['chunks']} chunks] {s['title']} — {s['url']}")


if __name__ == "__main__":
    app()
