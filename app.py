"""
도입부 생성기 웹 서버
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from generator import generate_intro, get_intro_count
from scraper import scrape_channel


@asynccontextmanager
async def lifespan(app: FastAPI):
    count = get_intro_count()
    if count > 0:
        print(f"✅ 도입부 데이터 로드 완료: {count}개")
    else:
        print("⚠️  도입부 데이터가 없습니다. /api/scrape 또는 python scraper.py를 실행하세요.")
    yield


app = FastAPI(title="도입부 생성기", lifespan=lifespan)

# 정적 파일 서빙
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class GenerateRequest(BaseModel):
    content: str
    style_note: str = ""


class ScrapeRequest(BaseModel):
    channel_url: str = "https://www.youtube.com/@Chasul_trader"


@app.get("/")
async def root():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/status")
async def status():
    """현재 상태 확인"""
    count = get_intro_count()
    return {
        "intro_count": count,
        "ready": count > 0,
    }


@app.post("/api/generate")
async def api_generate(req: GenerateRequest):
    """도입부 생성"""
    if not req.content.strip():
        raise HTTPException(status_code=400, detail="본문 내용을 입력해주세요.")

    count = get_intro_count()
    if count == 0:
        raise HTTPException(
            status_code=400,
            detail="도입부 데이터가 없습니다. 먼저 스크래핑을 실행해주세요.",
        )

    try:
        intro = generate_intro(req.content, req.style_note)
        return {"intro": intro}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/scrape")
async def api_scrape(req: ScrapeRequest):
    """채널 스크래핑 실행"""
    try:
        intros = scrape_channel(req.channel_url)
        return {
            "message": f"스크래핑 완료: {len(intros)}개 도입부 수집",
            "count": len(intros),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
