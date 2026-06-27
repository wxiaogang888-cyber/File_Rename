# ==============================================
# AI 响应解析器
# ==============================================
import json
import re
from typing import Optional, Any


class ResponseParser:
    """AI 响应解析器"""

    @staticmethod
    def extract_json(text: str) -> Optional[Any]:
        """从文本中提取 JSON"""
        if not text:
            return None

        # 清理 markdown 标记
        text = text.replace('```json', '').replace('```', '').strip()

        # 尝试直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 尝试匹配数组
        match = re.search(r'\[.*\]', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass

        # 尝试匹配对象
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass

        return None

    @staticmethod
    def extract_json_list(text: str, expected_count: int = None) -> list:
        """提取 JSON 数组，并确保长度"""
        result = ResponseParser.extract_json(text)
        if isinstance(result, list):
            if expected_count and len(result) >= expected_count:
                return result[:expected_count]
            return result
        if isinstance(result, dict):
            return [result]
        return []

    @staticmethod
    def parse_chat_result(text: str) -> dict:
        """解析聊天记录识别结果"""
        result = ResponseParser.extract_json(text)
        if isinstance(result, dict):
            return result
        if isinstance(result, list) and len(result) > 0:
            return result[0]
        return {"时间": "无", "核心内容": "识别失败", "全部聊天": "", "有时间标记": "否"}