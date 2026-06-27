# ==============================================
# 配置管理 - 使用 pydantic-settings 管理配置
# 所有敏感信息从环境变量读取
# ==============================================
import os
from pathlib import Path
from typing import List


class Settings:
    """应用配置管理类"""

    # 项目根目录
    BASE_DIR = Path(__file__).resolve().parent.parent

    # API 配置（从环境变量读取，有默认值）
    API_KEY = os.getenv("ARK_API_KEY", "")
    BASE_URL = os.getenv("ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
    MODEL_ID = os.getenv("ARK_MODEL_ID", "ep-20260612231550-hht5v")

    # 通用参数
    MAX_RETRY = int(os.getenv("ARK_MAX_RETRY", "3"))
    TIMEOUT = int(os.getenv("ARK_TIMEOUT", "90"))
    PDF_DPI = int(os.getenv("PDF_DPI", "200"))
    BATCH_SIZE = int(os.getenv("BATCH_SIZE", "10"))

    # 日志配置
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_DIR = BASE_DIR / "logs"

    # 分类体系（7类）
    CATEGORIES: List[str] = [
        "聊天记录",
        "转账记录",
        "票据",
        "资质",
        "合同",
        "短信截图",
        "其他"
    ]

    # 功能输出配置
    CHAT_SORT_FOLDER = "聊天记录_按时间排序"
    TRANSFER_EXCEL_NAME = "转账记录统计.xlsx"
    EVIDENCE_CATALOG_NAME = "证据目录.md"
    LITIGATION_COMPLAINT_NAME = "起诉状.md"
    LEGAL_OPINION_NAME = "代理意见.md"
    EVIDENCE_CHECKLIST_NAME = "证据清单.txt"
    CASE_INFO_FILE = "案情信息.txt"

    @classmethod
    def validate(cls) -> None:
        """验证必需配置项"""
        if not cls.API_KEY:
            print("[WARNING] ARK_API_KEY 未设置，请检查环境变量或 .env 文件")


# 全局配置实例
settings = Settings()