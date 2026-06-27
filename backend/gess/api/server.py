# ==============================================
# FastAPI 服务 - 本地 HTTP 服务
# Electron 通过 localhost:8000 调用
# ==============================================
import os
import traceback
from pathlib import Path

# 加载 .env 环境变量（必须在导入 config 之前）
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).resolve().parent.parent.parent / '.env'
    load_dotenv(env_path)
except ImportError:
    pass

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
from gess.config.logging_config import setup_logging
from gess.core.error_handler import ErrorCode

# 初始化日志
setup_logging()

app = FastAPI(
    title="案有序 AI 引擎",
    description="律师档案管理 AI 识别服务",
    version="1.0.0"
)

# CORS 配置 - 开发环境允许 localhost，生产环境应限制具体域名
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ==================== 全局异常处理器 ====================
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理 - 统一错误响应格式"""
    error_detail = str(exc)
    
    # 记录完整堆栈
    print(f"[ERROR] {request.method} {request.url}")
    print(traceback.format_exc())
    
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": error_detail,
            "detail": error_detail
        }
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """HTTP 异常处理"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.detail,
            "detail": exc.detail
        }
    )


# ==================== 请求模型 ====================
class ChatSortRequest(BaseModel):
    folder_path: str
    file_paths: Optional[list] = None  # 可选：指定要处理的文件列表
    case_info: Optional[dict] = None
    token: str = ""  # 云端服务认证token


class TransferStatRequest(BaseModel):
    folder_path: str
    file_paths: Optional[list] = None  # 可选：指定要处理的文件列表
    case_info: Optional[dict] = None
    token: str = ""  # 云端服务认证token


class LegalBriefRequest(BaseModel):
    folder_path: str
    case_info: dict
    token: str = ""  # 云端服务认证token


class EvidenceListRequest(BaseModel):
    folder_path: str
    case_info: dict
    token: str = ""  # 云端服务认证token


class ClassifyRequest(BaseModel):
    folder_path: str
    file_paths: Optional[list] = None  # 可选：指定要分类的文件列表，为空则处理全部
    token: str = ""  # 云端服务认证token


# ==================== 健康检查 ====================
@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "ok", "service": "an-youxu-ai"}


@app.get("/api/info")
async def service_info():
    """服务信息"""
    from gess.config.settings import settings
    return {
        "name": "案有序 AI 引擎",
        "version": "1.0.0",
        "model": settings.MODEL_ID,
        "categories": settings.CATEGORIES
    }


# ==================== AI 处理接口 ====================

def _setup_ai_client(token: str, function_type: str):
    """设置AI客户端的认证token和功能类型"""
    from gess.client.cloud_adapter import cloud_adapter
    from gess.core import ai_client as core_ai_client

    if token:
        cloud_adapter.set_token(token)
    core_ai_client._current_function_type = function_type
    core_ai_client._current_file_count = 1


@app.post("/api/chat/sort")
async def chat_sort(req: ChatSortRequest):
    """聊天记录排序"""
    try:
        _setup_ai_client(req.token, "chat_sort")
        from gess.modules.classifier import FileClassifier
        from gess.core.case_manager import case_manager
        
        classifier = FileClassifier()
        
        if req.case_info:
            case_manager.open_case(req.folder_path)
        
        output_folder = Path(req.folder_path) / "处理结果"
        output_folder.mkdir(parents=True, exist_ok=True)
        
        result = classifier.process_folder(
            req.folder_path,
            auto_classify=True,
            process_chat=True,
            process_transfer=False,
            generate_evidence_catalog=False,
            generate_complaint=False,
            log_callback=lambda msg, color=None: print(msg)
        )
        
        return {
            "success": True,
            "data": {"output_folder": str(output_folder)},
            "message": "聊天记录排序完成"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/transfer/stat")
async def transfer_stat(req: TransferStatRequest):
    """转账统计"""
    try:
        _setup_ai_client(req.token, "transfer_stat")
        from gess.modules.classifier import FileClassifier
        from gess.core.case_manager import case_manager
        
        classifier = FileClassifier()
        
        if req.case_info:
            case_manager.open_case(req.folder_path)
        
        output_folder = Path(req.folder_path) / "处理结果"
        output_folder.mkdir(parents=True, exist_ok=True)
        
        result = classifier.process_folder(
            req.folder_path,
            auto_classify=True,
            process_chat=False,
            process_transfer=True,
            generate_evidence_catalog=False,
            generate_complaint=False,
            log_callback=lambda msg, color=None: print(msg)
        )
        
        return {
            "success": True,
            "data": {"output_folder": str(output_folder)},
            "message": "转账统计完成"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/legal/brief")
async def legal_brief(req: LegalBriefRequest):
    """生成代理意见"""
    try:
        _setup_ai_client(req.token, "legal_brief")
        from gess.modules.classifier import FileClassifier
        from gess.core.case_manager import case_manager
        from gess.config import CASE_INFO_FILE
        
        classifier = FileClassifier()
        
        if req.case_info:
            case_manager.open_case(req.folder_path)
            case_info_text = req.case_info.get('description', '') or str(req.case_info)
            classifier.save_case_info(case_info_text, req.folder_path)
        
        output_folder = Path(req.folder_path) / "处理结果"
        output_folder.mkdir(parents=True, exist_ok=True)
        
        result = classifier.process_folder(
            req.folder_path,
            auto_classify=True,
            process_chat=False,
            process_transfer=False,
            generate_evidence_catalog=False,
            generate_complaint=True,
            generate_legal_opinion=True,
            log_callback=lambda msg, color=None: print(msg)
        )
        
        return {
            "success": True,
            "data": {"output_folder": str(output_folder)},
            "message": "代理意见生成完成"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/evidence/list")
async def evidence_list(req: EvidenceListRequest):
    """生成证据目录"""
    try:
        _setup_ai_client(req.token, "evidence_list")
        from gess.modules.classifier import FileClassifier
        from gess.core.case_manager import case_manager
        from gess.config import CASE_INFO_FILE
        
        classifier = FileClassifier()
        
        if req.case_info:
            case_manager.open_case(req.folder_path)
            case_info_text = req.case_info.get('description', '') or str(req.case_info)
            classifier.save_case_info(case_info_text, req.folder_path)
        
        output_folder = Path(req.folder_path) / "处理结果"
        output_folder.mkdir(parents=True, exist_ok=True)
        
        result = classifier.process_folder(
            req.folder_path,
            auto_classify=True,
            process_chat=False,
            process_transfer=False,
            generate_evidence_catalog=True,
            generate_complaint=False,
            log_callback=lambda msg, color=None: print(msg)
        )
        
        return {
            "success": True,
            "data": {"output_folder": str(output_folder)},
            "message": "证据目录生成完成"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/classify")
async def classify_files(req: ClassifyRequest):
    """批量分类识别文件 - 支持指定文件列表或处理整个文件夹"""
    try:
        _setup_ai_client(req.token, "classify")
        from gess.services.classify_service import ClassifyService
        from pathlib import Path
        
        service = ClassifyService()
        
        # 如果指定了文件列表，只处理这些文件；否则处理整个文件夹
        if req.file_paths and len(req.file_paths) > 0:
            file_paths = [Path(p) for p in req.file_paths if Path(p).exists()]
            if not file_paths:
                raise HTTPException(status_code=400, detail="未找到有效文件")
        else:
            file_paths = list(Path(req.folder_path).glob("*"))
            file_paths = [f for f in file_paths if f.is_file()]
        
        if not file_paths:
            return {
                "success": True,
                "data": {"files": []},
                "message": "没有可处理的文件"
            }
        
        results = service.batch_classify(file_paths)
        
        # 将分类结果应用到文件重命名
        from gess.modules.classifier import FileClassifier
        classifier = FileClassifier()
        log_callback = lambda msg, color=None: print(msg)
        
        output_folder = Path(req.folder_path)
        classifier.process_folder(
            str(output_folder),
            auto_classify=True,
            process_chat=False,
            process_transfer=False,
            generate_evidence_catalog=False,
            generate_complaint=False,
            log_callback=log_callback
        )
        
        return {
            "success": True,
            "data": {"files": results},
            "message": f"完成 {len(results)} 个文件的分类"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PYTHON_PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")