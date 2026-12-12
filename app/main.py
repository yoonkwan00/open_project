from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.services.inventory import init_db
from app.routers import ingredients
from app.routers import recipes
from app.routers import recognize


# app 폴더의 절대 경로
BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):

    init_db()

    print("SQLite 데이터베이스 초기화 완료")

    yield

    print("서버 종료")


app = FastAPI(
    title="자취생 냉장고 관리 웹",
    description="재료 관리 및 레시피 추천 서비스",
    version="0.5.0",
    lifespan=lifespan
)


# CSS 및 JavaScript 경로 설정
app.mount(
    "/static",
    StaticFiles(
        directory=str(BASE_DIR / "static")
    ),
    name="static"
)


# HTML 템플릿 설정
templates = Jinja2Templates(
    directory=str(BASE_DIR / "templates")
)


# API Router 등록
app.include_router(ingredients.router)
app.include_router(recipes.router)
app.include_router(recognize.router)


# 메인 웹페이지
@app.get("/", response_class=HTMLResponse)
def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# 서버 상태 확인
@app.get("/api/health")
def health_check():

    return {
        "status": "ok"
    }