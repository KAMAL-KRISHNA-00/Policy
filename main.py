"""FastAPI application entry point: run with uvicorn main:app --reload."""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api import router

app = FastAPI(title="PolicyClash API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)

# Vercel routes the hosted browser API under /api; local development keeps root routes.
api_app = FastAPI(title="PolicyClash API")
api_app.include_router(router)
app.mount("/api", api_app)


@app.exception_handler(Exception)
async def safe_error_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
