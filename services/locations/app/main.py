
import asyncio
import os

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.consumer import arret, consommer


@asynccontextmanager
async def lifespan(app: FastAPI):
    tache = None

    if os.getenv("CONSOMMATEUR_ACTIF", "1") != "0":
        tache = asyncio.create_task(consommer())

    yield

    if tache is not None:
        arret.set()
        tache.cancel()
        await asyncio.gather(tache, return_exceptions=True)


app = FastAPI(
    title="Service Locations",
    lifespan=lifespan,
)


@app.get("/health", tags=["monitoring"])
async def health():
    return {"status": "ok", "service": "locations"}


try:
    from app.routes import router

    app.include_router(router)
except ImportError:
    pass
