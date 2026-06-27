# ==============================================
# AI客户端 - 所有AI识别统一入口
# ==============================================
import base64
import json
import re
import sys
import time
import ssl
from pathlib import Path
import requests
import urllib3

_backend_dir = str(Path(__file__).resolve().parent.parent.parent)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from gess.config import API_KEY, BASE_URL, MODEL_ID, MAX_RETRY, TIMEOUT
from gess.core.error_handler import ErrorCode, friendly_error
from gess.prompts import prompt_manager


class AIClient:
    def __init__(self):
        self.headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self._local_proxy_available = None
        self._ssl_ctx = ssl.create_default_context()
        self._ssl_ctx.check_hostname = False
        self._ssl_ctx.verify_mode = ssl.CERT_NONE
        self._ssl_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        self._ssl_ctx.set_ciphers('DEFAULT@SECLEVEL=1')

    def _check_local_proxy(self):
        if self._local_proxy_available is not None:
            return self._local_proxy_available
        import os
        cloud_url = os.getenv("CLOUD_SERVER_URL", "")
        if cloud_url:
            self._local_proxy_url = cloud_url.rstrip("/")
            self._local_proxy_available = True
            return True
        self._local_proxy_available = False
        return False

    def encode_image(self, image_path):
        try:
            with open(image_path, "rb") as f:
                return base64.b64encode(f.read()).decode('utf-8')
        except FileNotFoundError:
            print(f"[AI] Image not found: {image_path}")
            return ""
        except PermissionError:
            print(f"[AI] Permission denied: {image_path}")
            return ""
        except Exception as e:
            print(f"[AI] Failed to encode image {image_path}: {e}")
            return ""

    def extract_json(self, text):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        match = re.search(r'\[.*\]', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                return [json.loads(match.group())]
            except json.JSONDecodeError:
                pass
        return None

    def _make_request(self, payload):
        """通用请求方法 - 支持直连火山引擎API或云端代理"""
        import os
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        messages = payload.get("messages", [])
        temperature = payload.get("temperature", 0.1)

        cloud_url = os.getenv("CLOUD_SERVER_URL", "")
        use_cloud = bool(cloud_url)
        use_local_proxy = self._check_local_proxy()

        if use_local_proxy:
            proxy_url = getattr(self, '_local_proxy_url', 'http://127.0.0.1:8001')
            print(f"  🔄 检测到本地代理服务 {proxy_url}，使用代理模式...")
            from gess.client.cloud_adapter import CloudAdapter
            local_adapter = CloudAdapter(server_url=proxy_url)
            function_type = getattr(self, '_current_function_type', 'classify')
            file_count = getattr(self, '_current_file_count', 1)
            return local_adapter.chat_completion(
                messages=messages,
                function_type=function_type,
                file_count=file_count,
                temperature=temperature
            )

        if use_cloud:
            from gess.client.cloud_adapter import cloud_adapter
            function_type = getattr(self, '_current_function_type', 'classify')
            file_count = getattr(self, '_current_file_count', 1)
            return cloud_adapter.chat_completion(
                messages=messages,
                function_type=function_type,
                file_count=file_count,
                temperature=temperature
            )

        if not API_KEY:
            raise Exception(
                "未配置API Key！请在.env文件中设置ARK_API_KEY，\n"
                "或者启动本地云端代理服务后重试。"
            )

        url = f"{BASE_URL}/chat/completions"
        data = {
            "model": MODEL_ID,
            "messages": messages,
            "temperature": temperature
        }

        last_error = None
        for retry in range(MAX_RETRY):
            try:
                if retry > 0:
                    wait_time = 2 ** retry
                    print(f"  ⏳ 等待 {wait_time} 秒后进行第 {retry + 1} 次重试...")
                    time.sleep(wait_time)

                response = self.session.post(
                    url,
                    json=data,
                    timeout=TIMEOUT + retry * 20,
                    verify=False
                )

                if response.status_code == 200:
                    try:
                        return response.json()
                    except ValueError:
                        last_error = Exception(f"响应不是有效的JSON: {response.text[:200]}")
                        print(f"  ❌ 响应解析失败: {response.text[:200]}")
                        continue
                elif response.status_code == 429:
                    print(f"  ⚠️  请求频率限制，等待5秒后重试...")
                    time.sleep(5)
                    continue
                elif response.status_code == 401:
                    raise Exception("API Key无效或已过期，请检查.env中的ARK_API_KEY配置")
                elif response.status_code >= 500:
                    print(f"  ⚠️  服务器错误: {response.status_code}，等待后重试...")
                    last_error = Exception(f"HTTP {response.status_code}: {response.text[:100]}")
                    time.sleep(2)
                    continue
                else:
                    error_msg = f"HTTP错误 {response.status_code}: {response.text[:200]}"
                    print(f"  ❌ {error_msg}")
                    raise Exception(error_msg)

            except (requests.exceptions.SSLError,
                    requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout,
                    requests.exceptions.ChunkedEncodingError) as e:
                last_error = e
                err_type = type(e).__name__
                print(f"  ❌ {err_type}: {str(e)[:120]}")
                if retry < MAX_RETRY - 1:
                    continue
                break
            except Exception as e:
                last_error = e
                err_str = str(e)
                if "API Key" in err_str or "HTTP错误" in err_str:
                    raise
                print(f"  ❌ 请求异常: {err_str[:120]}")
                if retry < MAX_RETRY - 1:
                    continue
                break

        error_msg = str(last_error) if last_error else "未知错误"
        raise Exception(
            f"AI连接失败（重试{MAX_RETRY}次后）\n"
            f"错误详情: {error_msg}\n\n"
            f"建议解决方法：\n"
            f"1. 检查网络连接是否正常\n"
            f"2. 确认API Key配置正确\n"
            f"3. 如果使用代理/VPN，尝试关闭后重试\n"
            f"4. 检查防火墙是否拦截了HTTPS请求"
        )

    def batch_classify(self, batch_files):
        """✅ 批量分类识别（核心功能）"""
        n = len(batch_files)

        prompt = prompt_manager.get("classify_batch", n=n)
        content = [{"type": "text", "text": prompt}]
        for file_info in batch_files:
            file_path = file_info[1] if len(file_info) > 1 else file_info[0]
            if file_path.suffix.lower() == '.pdf':
                from gess.core.pdf_processor import pdf_processor
                temp_img = file_path.parent / f"_temp_{file_path.stem}.png"
                pdf_processor.page_to_image(file_path, 0, temp_img)
                base64_img = self.encode_image(temp_img)
                if temp_img.exists():
                    temp_img.unlink()
            else:
                base64_img = self.encode_image(file_path)
            if base64_img:
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{base64_img}"}
                })

        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": content}],
            "temperature": 0.1
        }
        
        result = self._make_request(payload)
        if result:
            result_text = result['choices'][0]['message']['content']
            result_text = result_text.replace('```json', '').replace('```', '').strip()
            results = self.extract_json(result_text)
            if results and isinstance(results, list) and len(results) >= n:
                return results[:n]

        return [{"分类": "其他", "核心内容": "识别失败", "补充备注": "", "置信度": "低"}] * n

    def classify_single_image(self, file_info):
        """单张图片分类识别（异步并发用）

        :param file_info: (index, file_path) 元组
        :return: (index, result_dict, file_path)
        """
        idx, file_path = file_info
        max_retries = 3
        last_error = None

        for retry in range(max_retries):
            try:
                if file_path.suffix.lower() == '.pdf':
                    from gess.core.pdf_processor import pdf_processor
                    temp_img = file_path.parent / f"_temp_single_{file_path.stem}_{idx}.png"
                    try:
                        pdf_processor.page_to_image(file_path, 0, temp_img)
                        base64_img = self.encode_image(temp_img)
                    finally:
                        if temp_img.exists():
                            try:
                                temp_img.unlink()
                            except Exception:
                                pass
                else:
                    base64_img = self.encode_image(file_path)

                if not base64_img:
                    return (idx, {"分类": "其他", "核心内容": "图片编码失败", "补充备注": "", "置信度": "低"}, file_path)

                prompt = prompt_manager.get("classify_single")
                content = [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_img}"}}
                ]

                payload = {
                    "model": MODEL_ID,
                    "messages": [{"role": "user", "content": content}],
                    "temperature": 0.1
                }

                result = self._make_request(payload)
                if result:
                    result_text = result['choices'][0]['message']['content']
                    result_text = result_text.replace('```json', '').replace('```', '').strip()
                    parsed = self.extract_json(result_text)
                    if isinstance(parsed, dict):
                        return (idx, parsed, file_path)
                    if isinstance(parsed, list) and len(parsed) > 0:
                        return (idx, parsed[0], file_path)

                if retry < max_retries - 1:
                    time.sleep(1 + retry)
                    continue

            except Exception as e:
                last_error = e
                if retry < max_retries - 1:
                    time.sleep(2 ** retry)
                    continue

        return (idx, {"分类": "其他", "核心内容": "识别失败", "补充备注": "", "置信度": "低"}, file_path)

    def extract_single_chat(self, image_path):
        """逐张识别单张聊天截图
        
        每张图单独调用AI，不做批量处理，确保最高准确率。
        
        :param image_path: 单张图片路径
        :return: {"时间":"", "发送人":"", "核心内容":"", "全部聊天":"", "有时间标记":"是/否"}
        """
        base64_img = self.encode_image(image_path)
        if not base64_img:
            return {"时间":"未知", "核心内容":"图片编码失败", "全部聊天":"", "有时间标记":"否"}
        
        prompt = prompt_manager.get("chat_extract")
        
        payload = {
            "model": MODEL_ID,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_img}"}}
                ]
            }],
            "temperature": 0.1
        }
        
        result = self._make_request(payload)
        if result:
            result_text = result['choices'][0]['message']['content']
            result_text = result_text.replace('```json', '').replace('```', '').strip()
            parsed = self.extract_json(result_text)
            if isinstance(parsed, dict):
                return self._normalize_chat_result(parsed)
            # 如果返回的是数组，取第一个
            if isinstance(parsed, list) and len(parsed) > 0:
                return self._normalize_chat_result(parsed[0])
        
        return {"时间":"无", "核心内容":"识别失败", "全部聊天":"", "有时间标记":"否"}

    def _normalize_chat_result(self, result):
        """补全AI返回结果中可能缺失的字段，并清理多余时间"""
        defaults = {"时间":"无", "核心内容":"", "全部聊天":"", "有时间标记":"否"}
        for k, v in defaults.items():
            if k not in result:
                result[k] = v
        
        # 清理时间字段：AI可能返回多个时间用顿号/分号连接，只保留第一个
        time_val = result.get("时间", "")
        if time_val and time_val not in ("无", "未知", ""):
            # 按顿号、分号、逗号拆分，取第一个
            time_val = re.split(r'[、；;，,]', time_val)[0].strip()
            # 去掉可能的时间范围符号（如"20:52-21:03"）
            time_val = re.split(r'[-~～]', time_val)[0].strip()
            result["时间"] = time_val
        
        return result

    def match_chat_semantic(self, timeline_text, untimed_images):
        """AI语义推理匹配：根据完整时间线，判断无时间截图的位置
        
        :param timeline_text: 已排序的聊天时间线文本（每行一条）
        :param untimed_images: 无时间截图的信息列表，每个元素包含 {"文件":"文件名", "全部聊天":"全文内容"}
        :return: [{"文件":"xxx", "时间":"xxx", "置信度":"高/中/低", "理由":"xxx"}, ...]
        """
        if not untimed_images:
            return []
        
        images_text = ""
        for i, img in enumerate(untimed_images, 1):
            images_text += f"\n图片{i}（{img['文件']}）全文内容：\n{img.get('全部聊天', '')}\n"
        
        prompt = prompt_manager.get(
            "chat_match",
            timeline_count=len(timeline_text.split('\n')),
            timeline_text=timeline_text,
            image_count=len(untimed_images),
            images_text=images_text
        )
        
        content = [{"type": "text", "text": prompt}]
        
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": content}],
            "temperature": 0.2
        }
        
        result = self._make_request(payload)
        if result:
            result_text = result['choices'][0]['message']['content']
            result_text = result_text.replace('```json', '').replace('```', '').strip()
            results = self.extract_json(result_text)
            if results and isinstance(results, list):
                return results
        
        return []

    def extract_single_transfer(self, image_path):
        """逐张识别转账截图中的全部转账条目
        
        每张图单独调用AI，不做批量处理，确保最高准确率。
        一张图可能包含多条转账（列表页），全部提取。
        
        :param image_path: 单张图片路径
        :return: [{"类型":"", "对方":"", "金额(元)":0, "状态":"", "时间":"", "来源文件":"", "备注":""}, ...]
        """
        base64_img = self.encode_image(image_path)
        if not base64_img:
            # ========== 修复开始：修复未定义变量bug ==========
            # 兜底完全对齐字段
            return [{
                "类型": "未知",
                "对方": "未知",
                "金额(元)": 0.00,
                "状态": "失败",
                "时间": "未知",
                "来源文件": image_path.name,
                "备注": "图片编码失败"
            }]
            # ========== 修复结束 ==========

        prompt = prompt_manager.get("transfer_extract")

        content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_img}"}}
        ]
        
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": content}],
            "temperature": 0.1
        }
        
        result = self._make_request(payload)
        if result:
            result_text = result['choices'][0]['message']['content']
            result_text = result_text.replace('```json', '').replace('```', '').strip()
            results = self.extract_json(result_text)
            if results and isinstance(results, list):
                return results
        
        return [{"类型":"未知", "对方":"未知", "金额(元)":0.00, "状态":"失败", "时间":"未知", "备注":"识别失败"}]

    def generate_detailed_evidence_summary(self, files, category, log_callback=None, batch_size=10):
        """逐文件详实内容提取（全内容收集，非概括总结）
        
        :param files: 文件路径列表
        :param category: 证据分类名称
        :param log_callback: 日志回调
        :param batch_size: 每批处理数量
        :return: [{"文件名":"", "全部可见文字":"", "关键信息":"", "证据要点":""}, ...]
        """
        total = len(files)
        if total == 0:
            return []

        if log_callback:
            log_callback(f"  🔍 正在对「{category}」分类下 {total} 个文件做详实内容提取...")

        all_results = []
        
        for i in range(0, total, batch_size):
            batch = files[i:i + batch_size]
            n = len(batch)
            
            prompt = prompt_manager.get("evidence_detail", n=n, category=category)
            content = [{"type": "text", "text": prompt}]
            for file_path in batch:
                if file_path.suffix.lower() == '.pdf':
                    from gess.core.pdf_processor import pdf_processor
                    temp_img = file_path.parent / f"_temp_{file_path.stem}.png"
                    pdf_processor.page_to_image(file_path, 0, temp_img)
                    base64_img = self.encode_image(temp_img)
                    if temp_img.exists():
                        temp_img.unlink()
                else:
                    base64_img = self.encode_image(file_path)
                if base64_img:
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{base64_img}"}
                    })
            
            payload = {
                "model": MODEL_ID,
                "messages": [{"role": "user", "content": content}],
                "temperature": 0.1
            }
            
            result = self._make_request(payload)
            if result:
                result_text = result['choices'][0]['message']['content']
                result_text = result_text.replace('```json', '').replace('```', '').strip()
                results = self.extract_json(result_text)
                if results and isinstance(results, list):
                    all_results.extend(results[:n])
                else:
                    all_results.extend([{"文件名": f.name, "全部可见文字": "提取失败", "关键信息": "", "证据要点": ""} for f in batch])
            else:
                all_results.extend([{"文件名": f.name, "全部可见文字": "提取失败", "关键信息": "", "证据要点": ""} for f in batch])
        
        return all_results[:total]

    def generate_evidence_catalog(self, case_info, all_evidence_summary):
        """生成证据目录"""
        prompt = prompt_manager.get("evidence_catalog", case_info=case_info, all_evidence_summary=all_evidence_summary)
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
            "temperature": 0.3
        }
        
        result = self._make_request(payload)
        if result:
            return result['choices'][0]['message']['content'].strip()
        
        return "证据目录生成失败"

    def generate_litigation_complaint(self, case_info, all_evidence_summary):
        """生成起诉状"""
        prompt = prompt_manager.get("litigation_complaint", case_info=case_info, all_evidence_summary=all_evidence_summary)
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
            "temperature": 0.3
        }
        
        result = self._make_request(payload)
        if result:
            return result['choices'][0]['message']['content'].strip()
        
        return "起诉状生成失败"

    def generate_all_evidence_summary(self, category_summaries):
        """将7个分类的汇总 JSON 整合为一份全证据汇总"""
        import json as _json
        parts = []
        for cat in ["聊天记录", "转账记录", "票据", "资质", "合同", "短信截图", "其他"]:
            summary = category_summaries.get(cat)
            if not summary:
                continue
            parts.append(f"\n【{cat}】")
            parts.append(_json.dumps(summary, ensure_ascii=False, indent=2))
        
        all_text = "\n".join(parts)
        prompt = prompt_manager.get("all_evidence_summary", category_summaries=all_text)
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
            "temperature": 0.3
        }
        
        result = self._make_request(payload)
        if result:
            return result['choices'][0]['message']['content'].strip()

        return "全证据汇总生成失败"

    def generate_legal_opinion(self, case_info, all_evidence_summary):
        """生成代理意见（法律分析文书）

        综合案情和全证据汇总，生成一份完整的代理意见，供律师提交法院使用。
        内容包含：案件事实、法律依据、证据分析、代理意见四部分。

        Args:
            case_info: 案情信息文本
            all_evidence_summary: 全证据汇总内容
        Returns:
            代理意见文本（Markdown格式）
        """
        prompt = prompt_manager.get("legal_opinion", case_info=case_info, all_evidence_summary=all_evidence_summary)
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
            "temperature": 0.3
        }

        result = self._make_request(payload)
        if result:
            return result['choices'][0]['message']['content'].strip()

        return "代理意见生成失败"

    def generate_facts_law_evidence(self, case_info, all_evidence_summary):
        """根据案情和全证据汇总，梳理案件事实和证据证明逻辑"""
        prompt = prompt_manager.get("facts_law_evidence", case_info=case_info, all_evidence_summary=all_evidence_summary)
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
            "temperature": 0.3
        }
        
        result = self._make_request(payload)
        if result:
            return result['choices'][0]['message']['content'].strip()
        
        return "事实法律证据生成失败"

    def generate_defense_ruling(self, case_info, all_evidence_summary, fl_result):
        """根据案情、全证据汇总和事实法律证据，生成抗辩策略和裁决预判"""
        prompt = prompt_manager.get("defense_ruling", fl_result=fl_result, case_info=case_info, all_evidence_summary=all_evidence_summary)
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
            "temperature": 0.3
        }
        
        result = self._make_request(payload)
        if result:
            return result['choices'][0]['message']['content'].strip()
        
        return "案件抗辩与裁决生成失败"

    def generate_evidence_checklist(self, case_info):
        """根据案情生成证据清单"""
        prompt = prompt_manager.get("evidence_checklist", case_info=case_info)
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}]}],
            "temperature": 0.3
        }
        
        result = self._make_request(payload)
        if result:
            return result['choices'][0]['message']['content'].strip()
        
        return "证据清单生成失败"


ai_client = AIClient()