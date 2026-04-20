from fastapi import FastAPI, APIRouter
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import asyncio
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List
import uuid
from datetime import datetime


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")


# Define Models
class StatusCheck(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class StatusCheckCreate(BaseModel):
    client_name: str

# Add your routes to the router instead of directly to app
@api_router.get("/")
async def root():
    return {"message": "Hello World"}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.dict()
    status_obj = StatusCheck(**status_dict)
    _ = await db.status_checks.insert_one(status_obj.dict())
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find().to_list(1000)
    return [StatusCheck(**status_check) for status_check in status_checks]


# --- Intel monitor module ---
from intel.routes import build_router as build_intel_router  # noqa: E402
from intel import store as intel_store  # noqa: E402
from intel import scheduler as intel_scheduler  # noqa: E402

api_router.include_router(build_intel_router(db))

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


_worker_task: asyncio.Task | None = None


@app.on_event("startup")
async def startup_event():
    global _worker_task
    try:
        await intel_store.ensure_indexes(db)
        logger.info("intel: indexes ensured")
    except Exception as e:
        logger.exception(f"intel index error: {e}")
    # Start background worker
    try:
        loop = asyncio.get_event_loop()
        _worker_task = loop.create_task(intel_scheduler.worker_loop(db))
        logger.info("intel: worker started")
    except Exception as e:
        logger.exception(f"intel worker start error: {e}")


@app.on_event("shutdown")
async def shutdown_db_client():
    global _worker_task
    if _worker_task and not _worker_task.done():
        _worker_task.cancel()
    client.close()
