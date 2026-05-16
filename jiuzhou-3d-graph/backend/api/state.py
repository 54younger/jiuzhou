# Shared in-memory cache populated at startup.
# Routes import from here to avoid circular imports with main.py.
graph_cache: dict = {}
