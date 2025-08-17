from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from contextlib import asynccontextmanager
import time
import signal
a = 0 

import os 

print(f"{os.getenv('WORKER_CLASS') = }")

@asynccontextmanager
async def lifespan(app: FastAPI):
    origin = signal.getsignal(signal.SIGINT)
    def _handler(sig, frame):
        print("SIGINT")
        origin(sig, frame)
    signal.signal(signal.SIGINT, _handler)
    global a 
    """应用生命周期管理"""
    yield 
    a = 1 

app = FastAPI(lifespan=lifespan)

@app.get("/")
async def read_root():
    def stream():
        while a != 1:
            yield f"data: {a}\n\n"
            time.sleep(1)
    return StreamingResponse(stream(), media_type="text/event-stream")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
