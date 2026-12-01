"""Start the API with one command:  python -m app   (then open http://127.0.0.1:8000/docs)"""
import os

import uvicorn

from .main import create_app

if __name__ == "__main__":
    uvicorn.run(create_app(), host=os.environ.get("SMARTVITALS_API_HOST", "127.0.0.1"),
                port=int(os.environ.get("SMARTVITALS_API_PORT", 8000)))
