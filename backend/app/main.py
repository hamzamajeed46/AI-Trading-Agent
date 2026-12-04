from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.deps import lifespan
from app.routers import auth, broker, forward_test, recommendations

app = FastAPI(title="AI Trading Agent", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(broker.router)
app.include_router(recommendations.router)
app.include_router(forward_test.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
