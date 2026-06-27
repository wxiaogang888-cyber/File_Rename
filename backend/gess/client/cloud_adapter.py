# ==============================================
# 云端AI代理适配器 - 通过云端服务端调用AI
# 本地不再直接调用火山引擎，API Key只保存在云端
# ==============================================
import requests
from typing import Optional


class CloudAdapter:
    """云端AI代理适配器 - 替代直连火山引擎"""

    def __init__(self, server_url: str = "http://127.0.0.1:8001", token: str = ""):
        self.server_url = server_url.rstrip("/")
        self.token = token
        self.session = requests.Session()
        if token:
            self.session.headers.update({
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            })
        else:
            self.session.headers.update({
                "Content-Type": "application/json"
            })

    def set_token(self, token: str):
        """更新认证token"""
        self.token = token
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        })

    def chat_completion(
        self,
        messages: list,
        function_type: str = "classify",
        file_count: int = 1,
        temperature: float = 0.1,
        max_retry: int = 3,
        timeout: int = 120
    ) -> Optional[dict]:
        """
        通过云端服务端调用AI
        返回格式与火山引擎OpenAI兼容:
        {
            "choices": [{"message": {"content": "..."}}],
            ...
        }
        """
        url = f"{self.server_url}/api/ai/vision"
        payload = {
            "messages": messages,
            "function_type": function_type,
            "file_count": file_count
        }

        for retry in range(max_retry):
            try:
                if retry > 0:
                    print(f"  云端AI第 {retry + 1} 次重试...")

                response = self.session.post(url, json=payload, timeout=timeout)

                if response.status_code == 200:
                    data = response.json()
                    if data.get("success"):
                        return data.get("data")  # 返回完整的OpenAI响应
                    else:
                        error_msg = data.get("error") or data.get("message") or "未知错误"
                        print(f"  云端AI返回错误: {error_msg}")
                        if retry == max_retry - 1:
                            raise Exception(f"AI调用失败: {error_msg}")

                elif response.status_code == 401:
                    raise Exception("登录已过期，请重新登录")
                elif response.status_code == 402:
                    raise Exception("本月AI调用次数已用完，请升级套餐或充值")
                else:
                    print(f"  云端AI HTTP错误: {response.status_code}")
                    if retry == max_retry - 1:
                        raise Exception(f"云端服务返回错误: HTTP {response.status_code}")

            except requests.exceptions.Timeout:
                if retry == max_retry - 1:
                    raise Exception("AI服务响应超时，请稍后重试")
            except requests.exceptions.ConnectionError:
                if retry == max_retry - 1:
                    raise Exception("无法连接到云端服务，请检查网络")
            except Exception as e:
                if "登录已过期" in str(e) or "次数已用完" in str(e):
                    raise  # 不重试，直接抛出
                if retry == max_retry - 1:
                    raise Exception(f"AI调用失败: {str(e)}")

        return None


# 全局单例（token由API调用时动态设置）
cloud_adapter = CloudAdapter()