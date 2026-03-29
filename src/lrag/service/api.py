from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pathlib import Path
from typing import List, Optional
import os
import shutil

from lrag.config.models import AppConfig
from lrag.pipelines.offline import build_minimal_index
from lrag.pipelines.online import answer_question_with_codex

app = FastAPI(title="LRAG API")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
PROJECT_ROOT = Path("/Users/yangsheng/Documents/DevelopProj/AgentProj")
config = AppConfig()

class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    history: Optional[List[Message]] = []
    current_file: Optional[str] = None

class ChatResponse(BaseModel):
    answer: str
    citations: Optional[List[dict]] = []
    trace_id: Optional[str] = ""

@app.get("/api/health")
async def health():
    return {"status": "ok"}

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        print(f"收到聊天请求: {request.message} | current_file={request.current_file}")
        result = answer_question_with_codex(
            request.message,
            config,
            PROJECT_ROOT,
            current_file=request.current_file,
        )
        print("回答生成成功")
        return ChatResponse(
            answer=result.answer,
            citations=[{
                "title": c["title"],
                "snippet": c["snippet"],
                "score": c["score"],
                "url": f"/api/file?path={c['source_path']}",
            } for c in result.citations],
            trace_id="trace-" + os.urandom(4).hex(),
        )
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"API 发生错误:\n{error_detail}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    allowed_extensions = {".pdf", ".txt", ".md"}
    suffix = Path(file.filename).suffix.lower()
    if suffix not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {suffix}，仅支持 PDF/TXT/MD")

    raw_dir = PROJECT_ROOT / config.paths.raw_data_dir
    raw_dir.mkdir(parents=True, exist_ok=True)

    file_path = raw_dir / file.filename
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # 删除旧索引，强制重建
    index_path = config.paths.index_path(PROJECT_ROOT)
    if index_path.exists():
        index_path.unlink()

    try:
        build_minimal_index(config, PROJECT_ROOT)
        return {
            "filename": file.filename,
            "path": str(file_path),
            "status": "indexed",
        }
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"索引构建失败:\n{error_detail}")
        raise HTTPException(status_code=500, detail=f"Indexing failed: {str(e)}")


@app.get("/api/file")
async def get_file(path: str):
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    # 限制只能访问 raw_data_dir 下的文件，防止路径遍历
    raw_dir = (PROJECT_ROOT / config.paths.raw_data_dir).resolve()
    if not str(file_path.resolve()).startswith(str(raw_dir)):
        raise HTTPException(status_code=403, detail="无权访问该文件")
    return FileResponse(path=str(file_path), filename=file_path.name)

# Mount frontend static files
frontend_path = PROJECT_ROOT / "frontend"
if frontend_path.exists():
    app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
