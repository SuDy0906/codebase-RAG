from fastapi import APIRouter

from service import stream_answer

router = APIRouter()


@router.post("/chat")
async def chat():
    return await stream_answer()
