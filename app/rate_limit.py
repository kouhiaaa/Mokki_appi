from slowapi import Limiter
from slowapi.util import get_remote_address

# Shared limiter instance. Lives in its own module (rather than app/main.py)
# so routers can import and apply @limiter.limit(...) to individual routes
# without creating a circular import with main.py, which registers the
# routers and wires this limiter into app.state.
limiter = Limiter(key_func=get_remote_address)
