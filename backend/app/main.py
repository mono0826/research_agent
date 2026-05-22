from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.logging_config import setup_logging

load_dotenv()
setup_logging()

from app.api.stream import research_stream_response
from app.config import get_settings
from app.llm_setup import apply_llm_environment

get_settings.cache_clear()
from app.crew.pipeline import run_research_pipeline
from app.models.schemas import ResearchRequest, ResearchResponse

@asynccontextmanager
async def lifespan(_: FastAPI):
    apply_llm_environment(get_settings())
    yield


app = FastAPI(
    title="论文精读与综述生成系统",
    description="基于 CrewAI 的多智能体文献检索、相关度图谱与综述生成 API",
    version="1.0.0",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    s = get_settings()
    return {
        "status": "ok",
        "llm_enabled": s.llm_configured,
        "llm_model": s.openai_model_name if s.llm_configured else None,
        "crewai_model": s.crewai_model if s.llm_configured else None,
        "crewai_provider": s.crewai_provider if s.llm_configured else None,
        "api_base": s.openai_api_base if s.llm_configured else None,
    }


@app.post("/api/research", response_model=ResearchResponse)
def research(req: ResearchRequest):
    direction = req.direction.strip()
    if len(direction) < 2:
        raise HTTPException(status_code=400, detail="研究方向描述过短")
    try:
        return run_research_pipeline(direction, req.max_papers)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/research/stream")
async def research_stream(req: ResearchRequest):
    """SSE 流式返回各阶段进度与最终结果。"""
    direction = req.direction.strip()
    if len(direction) < 2:
        raise HTTPException(status_code=400, detail="研究方向描述过短")
    return research_stream_response(req)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
    )
