from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import uvicorn
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from src.routing import RoadNetwork
from src.osm_graph import resolve_graph_path

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app):
    app.state.network = None
    app.state.network_error = False

    async def prepare():
        try:
            graph_path = await asyncio.to_thread(
                resolve_graph_path, BASE_DIR / ".cache/osm", BASE_DIR / "static/data/hanoi_map.json")
            app.state.network = await asyncio.to_thread(
                RoadNetwork, graph_path, BASE_DIR / ".cache/routing")
        except Exception:
            app.state.network_error = True
            logging.exception("Could not prepare road network")

    task = asyncio.create_task(prepare())
    yield
    await task


app = FastAPI(lifespan=lifespan)

# The deployed Vite frontend has a different origin from this API.
# Set CORS_ORIGINS on the hosting platform to the exact frontend URL(s),
# separated by commas. Local Vite ports remain allowed for development.
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173,http://127.0.0.1:5174",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, error):
    # Do not echo non-finite input values into a JSON error response.
    return JSONResponse(status_code=422, content={"detail": [
        {key: item[key] for key in ("loc", "msg", "type")}
        for item in error.errors()
    ]})


# The graph is backend data; expose only UI assets.
app.mount("/static/JS", StaticFiles(directory=BASE_DIR / "static/JS"), name="scripts")
app.mount("/static/CSS", StaticFiles(directory=BASE_DIR / "static/CSS"), name="styles")
app.mount("/david", StaticFiles(directory=BASE_DIR / "david"), name="david")
app.mount("/static/david", StaticFiles(directory=BASE_DIR / "david"), name="david_static")

from src.api.routes import router

app.include_router(router)

@app.get("/")
def home():
    return FileResponse(BASE_DIR / "templates" / "index.html")

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=False
    )
