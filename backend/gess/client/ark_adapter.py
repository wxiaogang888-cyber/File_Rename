# ==============================================
# AI 客户端 HTTP 适配层
# 现已改为通过云端服务端调用AI（API Key不下发）
# ==============================================
import requests
from typing import Optional, Any
from gess.config.settings import settings
from gess.core.error_handler import ErrorCode, friendly_error


class ArkAdapter:
    """AI适配器（通过云端服务端代理）"""

    def __init__(self):
        self.max_retry = settings.MAX_RETRY
        self.timeout = settings.TIMEOUT
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json"
        })

    def set_token(self, token: str):
        """设置云端服务认证token"""
        self.session.headers.update({
            "Authorization": f"Bearer {token}"
        })

    def chat_completion(
        self,
        messages: list[dict],
        temperature: float = 0.1
    ) -> Optional[dict]:
        """通用聊天补全请求 - 通过云端服务端代理"""
        from gess.client.cloud_adapter import cloud_adapter

        return cloud_adapter.chat_completion(
            messages=messages,
            function_type="classify",  # ClassifyService只用于分类
            file_count=1,
            temperature=temperature
        )

    def vision_chat(
        self,
        prompt: str,
        images: list[dict],
        temperature: float = 0.1
    ) -> Optional[dict]:
        """视觉识别请求"""
        content = [{"type": "text", "text": prompt}] + images
        return self.chat_completion(
            messages=[{"role": "user", "content": content}],
            temperature=temperature
        )