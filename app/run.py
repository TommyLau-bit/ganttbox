import asyncio
import uvicorn
from .engine.scheduler import start_scheduler
from .main import app


def main():
    # Start scheduler in the background when API starts
    start_scheduler()
    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()


