from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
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
PROJECT_ROOT = Path("/Users/yangsheng/DevelopProj/AgentProj/RAGProj")
config = AppConfig()

class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    history: Optional[List[Message]] = []

class ChatResponse(BaseModel):
    answer: str
    citations: Optional[List[dict]] = []
    trace_id: Optional[str] = ""

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        print(f"收到聊天请求: {request.message}")
        # 使用 Codex 版本的问答流程
        answer = answer_question_with_codex(request.message, config, PROJECT_ROOT)
        print("回答生成成功")
        return ChatResponse(answer=answer, trace_id="trace-" + os.urandom(4).hex())
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"API 发生错误:\n{error_detail}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    raw_dir = PROJECT_ROOT / config.paths.raw_data_dir
    raw_dir.mkdir(parents=True, exist_ok=True)

    file_path = raw_dir / file.filename
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        build_minimal_index(config, PROJECT_ROOT)
        return {"filename": file.filename, "status": "indexed"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Indexing failed: {str(e)}")

# Mount frontend static files
frontend_path = PROJECT_ROOT / "frontend"
if frontend_path.exists():
    app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
