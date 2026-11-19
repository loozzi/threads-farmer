import uvicorn
from fastapi import FastAPI

from src.api.routers import (
    accounts, approvals, crawler, ideas, personas, posts, products, threads, threads_auth,
)

app = FastAPI(
    title="Threads Farmer API",
    version="1.0.0",
    description="API để generate content ideas cho Threads affiliate marketing.",
)

app.include_router(ideas.router, prefix="/api/v1")
app.include_router(products.router, prefix="/api/v1")
app.include_router(posts.router, prefix="/api/v1")
app.include_router(crawler.router, prefix="/api/v1")
app.include_router(accounts.router, prefix="/api/v1")
app.include_router(threads_auth.router, prefix="/api/v1")
app.include_router(threads.router, prefix="/api/v1")
app.include_router(personas.router, prefix="/api/v1")
app.include_router(approvals.router, prefix="/api/v1")
threads.register_publisher_error_handlers(app)


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run("src.main:app", host="0.0.0.0", port=8001, reload=True)
