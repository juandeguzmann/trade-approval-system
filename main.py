import uvicorn

from trade_approval.api import app

if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000, reload=False)
