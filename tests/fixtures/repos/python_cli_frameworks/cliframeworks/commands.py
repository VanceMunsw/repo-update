"""Command handler fixture."""

from __future__ import annotations


def cmd_auth(args: str = "") -> int:
    """Handle the auth command."""
    _ = args
    return 0
