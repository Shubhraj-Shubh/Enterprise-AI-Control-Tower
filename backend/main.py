from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers.agent_router import router as agent_router

app = FastAPI(title="Enterprise AI Control Tower API")

# Add CORS middleware to support direct API calls from frontend or dev tools
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register the modular router
app.include_router(agent_router)

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "Enterprise AI Control Tower API"}

# Run this server using: python -m uvicorn main:app --reload --port 8000