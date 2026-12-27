"""The real API with scripted providers, for frontend/e2e/flows.spec.ts. No LLM, no database.

    backend/.venv/Scripts/python scripts/e2e_server.py      # http://127.0.0.1:8001
"""

import uvicorn
from make_ui_samples import build_app

if __name__ == "__main__":
    uvicorn.run(build_app(), host="127.0.0.1", port=8001, log_level="warning")
