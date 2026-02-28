from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
import asyncio
import logging

from database import connect_to_mongo, close_mongo_connection
from config import settings
from sql_database import connect_to_sql, close_sql_connection, get_async_session
from sqlalchemy import text
from routers import auth, content, chat
from routers.x_auth import router as x_auth_router
from routers.facebook_auth import router as facebook_auth_router
from routers.news import router as news_router
from ai_service import AIService
from linkedin_scheduler import linkedin_scheduler
from x_scheduler import x_scheduler
from facebook_scheduler import facebook_scheduler

# Configure logging
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Alfred Content Creation AI Agent",
    description="AI-powered social media content creation platform",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)

# Include routers
app.include_router(auth.router)
app.include_router(content.router)
app.include_router(chat.router)
app.include_router(x_auth_router)
app.include_router(facebook_auth_router)
app.include_router(news_router)

# Mount static files for uploads
if os.path.exists("uploads"):
    app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

@app.on_event("startup")
async def startup_db_client():
    if settings.use_sql:
        await connect_to_sql()
    else:
        await connect_to_mongo()
    # Start schedulers for both backends (SQL-aware schedulers are implemented)
    linkedin_scheduler_task = asyncio.create_task(linkedin_scheduler.start_scheduler())
    x_scheduler_task = asyncio.create_task(x_scheduler.start_scheduler())
    facebook_scheduler_task = asyncio.create_task(facebook_scheduler.start_scheduler())

@app.on_event("shutdown")
async def shutdown_db_client():
    # Stop the schedulers
    linkedin_scheduler.stop_scheduler()
    x_scheduler.stop_scheduler()
    facebook_scheduler.stop_scheduler()
    
    if settings.use_sql:
        await close_sql_connection()
    else:
        await close_mongo_connection()

@app.get("/")
async def root():
    return {
        "message": "Welcome to Alfred Content Creation AI Agent",
        "version": "1.0.0",
        "docs": "/docs"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "message": "Service is running"}

@app.get("/health/sql")
async def sql_health_check():
    if not settings.use_sql:
        return {"status": "disabled", "message": "SQL backend not enabled (USE_SQL=false)"}
    try:
        Session = get_async_session()
        async with Session() as session:
            result = await session.execute(text("SELECT 1"))
            one = result.scalar()
            db_name_res = await session.execute(text("SELECT DATABASE()"))
            db_name = db_name_res.scalar()
            version_res = await session.execute(text("SELECT VERSION()"))
            version = version_res.scalar()
        return {
            "status": "healthy" if one == 1 else "unknown",
            "database": db_name,
            "version": version,
            "message": "SQL connection OK" if one == 1 else "Unexpected SQL response"
        }
    except Exception as e:
        return {"status": "unhealthy", "message": f"SQL error: {str(e)}"}

@app.get("/health/ai")
async def ai_health_check():
    """Check if the OpenAI service is working."""
    try:
        ai_service = AIService()
        is_working = await ai_service.test_api_connection()
        if is_working:
            return {
                "status": "healthy",
                "ai_service": "OpenAI API is working",
                "message": "AI service is operational"
            }
        else:
            return {
                "status": "unhealthy",
                "ai_service": "OpenAI API test failed",
                "message": "AI service is not responding properly"
            }
    except Exception as e:
        return {
            "status": "unhealthy",
            "ai_service": "OpenAI API error",
            "message": f"AI service error: {str(e)}"
        }

@app.get("/ai/models")
async def list_ai_models():
    """List available OpenAI models."""
    try:
        ai_service = AIService()
        models = await ai_service.list_available_models()
        return {
            "status": "success",
            "models": models,
            "current_model": ai_service.model
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to list models: {str(e)}"
        }

@app.post("/ai/set-model")
async def set_ai_model(model_name: str):
    """Set the OpenAI model to use."""
    try:
        ai_service = AIService()
        ai_service.set_model(model_name)
        return {
            "status": "success",
            "message": f"Model changed to {model_name}",
            "current_model": ai_service.model
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to set model: {str(e)}"
        }

# Serve uploaded images
@app.get("/uploads/{filename}")
async def get_uploaded_file(filename: str):
    file_path = f"uploads/{filename}"
    if os.path.exists(file_path):
        return FileResponse(file_path)
    raise HTTPException(status_code=404, detail="File not found")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
