"""Development entry point: python run.py."""
from __future__ import annotations

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    host = os.getenv("SMART_INV_HOST", "127.0.0.1")
    port = int(os.getenv("SMART_INV_PORT", "5000"))
    # The debug reloader would open the embedded SeekDB runtime twice in the
    # same process; keep it disabled for this project.
    app.run(host=host, port=port, debug=False, use_reloader=False)
