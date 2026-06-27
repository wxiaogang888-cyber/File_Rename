# gess/config/__init__.py
from .settings import settings, Settings
from .logging_config import setup_logging, get_logger

# API 配置
API_KEY = settings.API_KEY
BASE_URL = settings.BASE_URL
MODEL_ID = settings.MODEL_ID

# 通用参数
PDF_DPI = settings.PDF_DPI
MAX_RETRY = settings.MAX_RETRY
TIMEOUT = settings.TIMEOUT

# 分类体系和输出配置
CATEGORIES = settings.CATEGORIES
CHAT_SORT_FOLDER = settings.CHAT_SORT_FOLDER
TRANSFER_EXCEL_NAME = settings.TRANSFER_EXCEL_NAME
EVIDENCE_CATALOG_NAME = settings.EVIDENCE_CATALOG_NAME
LITIGATION_COMPLAINT_NAME = settings.LITIGATION_COMPLAINT_NAME
LEGAL_OPINION_NAME = settings.LEGAL_OPINION_NAME
EVIDENCE_CHECKLIST_NAME = settings.EVIDENCE_CHECKLIST_NAME
CASE_INFO_FILE = settings.CASE_INFO_FILE

__all__ = [
    "settings", "Settings", "setup_logging", "get_logger",
    "API_KEY", "BASE_URL", "MODEL_ID",
    "PDF_DPI", "MAX_RETRY", "TIMEOUT", "CATEGORIES",
    "CHAT_SORT_FOLDER", "TRANSFER_EXCEL_NAME", "EVIDENCE_CATALOG_NAME",
    "LITIGATION_COMPLAINT_NAME", "LEGAL_OPINION_NAME", "EVIDENCE_CHECKLIST_NAME",
    "CASE_INFO_FILE"
]