# ==============================================
# 配置文件 - 向后兼容导出
# 所有配置项从 gess.config.settings 读取
# 敏感信息从环境变量读取，不再硬编码
# ==============================================
from gess.config.settings import settings

# API配置（向后兼容，从 settings 导出）
API_KEY = settings.API_KEY
BASE_URL = settings.BASE_URL
MODEL_ID = settings.MODEL_ID

# 通用参数
MAX_RETRY = settings.MAX_RETRY
TIMEOUT = settings.TIMEOUT
PDF_DPI = settings.PDF_DPI

# 分类体系（7类）
CATEGORIES = settings.CATEGORIES

# 功能输出配置
CHAT_SORT_FOLDER = settings.CHAT_SORT_FOLDER
TRANSFER_EXCEL_NAME = settings.TRANSFER_EXCEL_NAME
EVIDENCE_CATALOG_NAME = settings.EVIDENCE_CATALOG_NAME
LITIGATION_COMPLAINT_NAME = settings.LITIGATION_COMPLAINT_NAME
LEGAL_OPINION_NAME = settings.LEGAL_OPINION_NAME
EVIDENCE_CHECKLIST_NAME = settings.EVIDENCE_CHECKLIST_NAME
CASE_INFO_FILE = settings.CASE_INFO_FILE