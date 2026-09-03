from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import CORS_ORIGINS
from app.routers import analytics, auth, network, news

app = FastAPI(
    title="IDX Stock Backend",
    docs_url="/swagger",
    redoc_url="/docs",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Payload-Bytes", "X-Content-Length", "Content-Length"],
)



@app.get("/health")
def health():
    return {"ok": True}


app.include_router(analytics.router)
app.include_router(auth.router)
app.include_router(news.router)
app.include_router(network.router)
