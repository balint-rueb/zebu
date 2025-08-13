from fastapi import APIRouter
from fastapi import FastAPI
import asyncio
from contextlib import asynccontextmanager
from utils.set_up import get_json_schema,get_chroma_client,get_metrics_collector

context = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    #initialize all the static objects that are used across application lifepsan
    #im starting a new thread for each function which is not very efficient but im leaving it for now
    context["chroma_client"] = await asyncio.to_thread(get_chroma_client)
    context["json_schema"] = await asyncio.to_thread(get_json_schema)
    context["metrics_collector"] = await asyncio.to_thread(get_metrics_collector)
    yield
    #this is where I would need to safely close/remove the above objects but im unsure if they need management or they do it themselves
    context.clear()


app = FastAPI(lifespan=lifespan)

api_router = APIRouter()
api_router.include_router(login.router)
api_router.include_router(users.router)
api_router.include_router(utils.router)
api_router.include_router(items.router)