"""Typer-style CLI fixture."""

from __future__ import annotations

import typer

app = typer.Typer()


@app.command("serve")
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Host to bind."),
    port: int = typer.Option(8000, "--port"),
) -> None:
    """Serve traffic."""
    _ = (host, port)
