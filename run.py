"""Start the server:  python run.py"""
import uvicorn

from app.config import HOST, PORT

if __name__ == "__main__":
    uvicorn.run("app.server:app", host=HOST, port=PORT, reload=False, log_level="warning")
