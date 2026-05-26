"""Client API for the staleapi fixture."""


def connect(url, timeout=30):
    """Create a connection to a remote service."""
    return {"url": url, "timeout": timeout}

