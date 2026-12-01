"""Start the dashboard with one command:  python -m dashboard   (then open http://127.0.0.1:8080)"""
import os

import uvicorn

from .server import create_dashboard

if __name__ == "__main__":
    uvicorn.run(create_dashboard(), host=os.environ.get("SMARTVITALS_DASHBOARD_HOST", "127.0.0.1"),
                port=int(os.environ.get("SMARTVITALS_DASHBOARD_PORT", 8080)))
