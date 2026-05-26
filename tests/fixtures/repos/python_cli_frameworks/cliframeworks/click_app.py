"""Click-style CLI fixture."""

from __future__ import annotations

import click


@click.command("deploy")
@click.option("--profile", default="dev", help="Deployment profile.")
@click.argument("target")
def deploy(profile: str, target: str) -> None:
    """Deploy a target."""
    _ = (profile, target)
