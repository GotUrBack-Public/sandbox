"""Small SQLite record-management library with an optional web interface."""

import logging

from .storage import ConflictError, DataStore, DuplicateRecordError, RecordNotFoundError

__version__ = "1.0.0"

# Stay silent unless the application configures logging (the web server does).
logging.getLogger("datalib").addHandler(logging.NullHandler())

__all__ = [
    "ConflictError",
    "DataStore",
    "DuplicateRecordError",
    "RecordNotFoundError",
    "__version__",
]
