# ==============================================
# 模块1：文件识别分类 + 重命名 + 自动归类 + 扩展功能
# ==============================================
import shutil
import re
import os
import threading
from pathlib import Path
from datetime import datetime
import sys
import json
import pandas as pd
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

_backend_dir = str(Path(__file__).resolve().parent.parent.parent)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from gess.core import pdf_processor
from gess.core import ai_client
from gess.config import (
    CHAT_SORT_FOLDER, TRANSFER_EXCEL_NAME,
    EVIDENCE_CATALOG_NAME, LITIGATION_COMPLAINT_NAME,
    LEGAL_OPINION_NAME, EVIDENCE_CHECKLIST_NAME, CASE_INFO_FILE
)
from gess.core import history_manager
from gess.core.case_manager import case_manager

# 提取的独立工具模块
from gess.modules.utils.text_utils import clean_text, clean_for_match, longest_common_substring_len
from gess.modules.utils.time_parser import parse_time, adjust_time, format_time_str


class FileClassifier:
    def __init__(self):
        self.counter = {}
        self.lock = None
        self.case_info = ""  # 保存案情信息
        self.evidence_counter = {}  # 证据编号计数器 {分类: 编号}
        self.enable_evidence_number = True  # 是否启用证据编号

        # 初始化功能处理器
        from gess.modules.processors.chat_processor import ChatProcessor
        from gess.modules.processors.transfer_processor import TransferProcessor
        self.chat_processor = ChatProcessor(ai_client)
        self.transfer_processor = TransferProcessor(ai_client)

    def set_lock(self, lock):
        self.lock = lock

    def save_case_info(self, case_info, case_root_path):
        """保存案情信息到案件根目录（固定位置）"""
        self.case_info = case_info
        case_file = Path(case_root_path) / CASE_INFO_FILE
        with open(case_file, 'w', encoding='utf-8') as f:
            f.write(case_info)

    def load_case_info(self, case_root_path):
        """从案件根目录加载案情信息（固定位置）"""
        case_file = Path(case_root_path) / CASE_INFO_FILE
        if case_file.exists():
            with open(case_file, 'r', encoding='utf-8') as f:
                self.case_info = f.read()
        return self.case_info

    def clean_text(self, text):
        """清理文本：移除非法文件名字符，限制长度（委托给 utils.text_utils）"""
        return clean_text(text)

    def _clean_for_match(self, text):
        """清理文本用于上下文匹配（委托给 utils.text_utils）"""
        return clean_for_match(text)

    def _longest_common_substring_len(self, s1, s2):
        """计算最长公共子串长度（委托给 utils.text_utils）"""
        return longest_common_substring_len(s1, s2)

    def _parse_time(self, time_str):
        """解析时间字符串（委托给 utils.time_parser）"""
        return parse_time(time_str)

    def _adjust_time(self, time_str, delta_seconds):
        """时间微调（委托给 utils.time_parser）"""
        return adjust_time(time_str, delta_seconds)

    def _format_time_str(self, time_str):
        """格式化时间字符串为文件名用的中文格式
        
        输入可以是任意识别结果（中文或数字），输出统一为：06月11日_20：47
        """
        dt = self._parse_time(time_str)
        if dt.year == 9999:
            # 兜底：先清理多时间，再简单清洗（"、"等已在 _parse_time 中处理，这里再做一次确保）
            t = re.split(r'[、；;，,\n]', time_str)[0].strip()
            t = t.replace('未知', '').strip()
            return t.replace('-', '').replace(':', '').replace(' ', '_')
        if dt.year >= 2000:
            result = f"{dt.year}年{dt.month:02d}月{dt.day:02d}日"
        else:
            result = f"{dt.month:02d}月{dt.day:02d}日"
        if dt.hour > 0 or dt.minute > 0:
            result += f"_{dt.hour:02d}：{dt.minute:02d}"
        return result

    def generate_filename(self, analyze_result, ext):
        category = analyze_result.get('分类', '其他') or '其他'
        content = analyze_result.get('核心内容', '未知') or '未知'
        remark = analyze_result.get('补充备注', '') or ''
        confidence = analyze_result.get('置信度', '低') or '低'

        # 生成证据编号（新格式：如"转账1"、"票据2"）
        evidence_number = self._generate_evidence_number(category)

        if confidence == '低' or '失败' in content:
            base_name = "未识别文件"
        else:
            # 清理核心内容，取前15个字符
            content = self.clean_text(content)[:15]
            # 新命名格式：{分类简称}{序号}——{核心内容}
            base_name = content

        key = f"{category}_{base_name}_{ext}"
        if key not in self.counter:
            self.counter[key] = 0
        self.counter[key] += 1
        if self.counter[key] > 1:
            base_name = f"{base_name}_{self.counter[key]:02d}"

        # 新命名格式：{分类简称}{序号}——{核心内容}.{扩展名}
        if self.enable_evidence_number and evidence_number:
            final_name = f"{evidence_number}——{base_name}{ext}"
        else:
            final_name = f"{base_name}{ext}"

        return final_name, category

    def _generate_evidence_number(self, category):
        """生成证据编号，格式：证据{分类序号}-{序号}"""
        if not self.enable_evidence_number:
            return ""
        
        # 分类简称映射（与AI返回的7类严格对齐）
        category_short_names = {
            "聊天记录": "聊天",
            "转账记录": "转账",
            "票据": "票据",
            "资质": "资质",
            "合同": "合同",
            "短信截图": "短信",
            "其他": "其他"
        }
        
        short_name = category_short_names.get(category, "其他")
        
        # 初始化计数器
        if category not in self.evidence_counter:
            self.evidence_counter[category] = 0
        self.evidence_counter[category] += 1
        
        # 新命名格式：{分类简称}{序号}
        return f"{short_name}{self.evidence_counter[category]}"

    def safe_rename(self, old_path, new_name):
        new_path = old_path.parent / new_name
        counter = 1
        while new_path.exists() and new_path != old_path:
            name_without_ext = new_name.rsplit('.', 1)[0]
            ext = '.' + new_name.rsplit('.', 1)[1] if '.' in new_name else ''
            new_path = old_path.parent / f"{name_without_ext}_{counter}{ext}"
            counter += 1
        if new_path != old_path:
            try:
                old_path.rename(new_path)
                return new_path.name, new_path
            except:
                return old_path.name, old_path
        return new_name, new_path

    def _get_unique_target_path(self, target_dir, file_name):
        """获取不冲突的目标路径：如果目标已存在，自动加序号 _1、_2...

        用于复制文件时避免同名覆盖（如 两个子文件夹里都有 test.jpg）。

        Args:
            target_dir: 目标文件夹
            file_name: 文件名
        Returns:
            不冲突的完整路径
        """
        target = Path(target_dir) / file_name
        if not target.exists():
            return target
        # 同名已存在，加序号
        stem = Path(file_name).stem
        ext = Path(file_name).suffix
        counter = 1
        while target.exists():
            target = Path(target_dir) / f"{stem}_{counter}{ext}"
            counter += 1
        return target

    def scan_files(self, folder):
        """扫描文件，区分图片/单页PDF/多页PDF"""
        tasks = []
        image_exts = ['.jpg', '.jpeg', '.png', '.webp', '.bmp']

        for file in folder.iterdir():
            if not file.is_file():
                continue
            suffix = file.suffix.lower()

            if suffix in image_exts:
                tasks.append(('image', file, 1))
            elif suffix == '.pdf' and pdf_processor.has_fitz:
                page_count = pdf_processor.get_page_count(file)
                if page_count == 1:
                    tasks.append(('pdf_single', file, 1))
                elif page_count > 1:
                    tasks.append(('pdf_multi', file, page_count))

        return tasks

    def prepare_and_expand_tasks(self, source_folder, output_folder):
        """准备所有任务：复制图片、PDF拆分"""
        all_tasks = []
        source_tasks = self.scan_files(source_folder)

        for task_type, file_path, count in source_tasks:
            if task_type == 'image':
                new_path = output_folder / file_path.name
                shutil.copy2(file_path, new_path)
                all_tasks.append(('image', new_path))

            elif task_type == 'pdf_single':
                new_path = output_folder / file_path.name
                shutil.copy2(file_path, new_path)
                all_tasks.append(('pdf', new_path))

            elif task_type == 'pdf_multi':
                subfolder = output_folder / file_path.stem
                subfolder.mkdir(exist_ok=True)
                for page_num in range(count):
                    img_name = f"{file_path.stem}_第{page_num + 1}页.png"
                    img_path = subfolder / img_name
                    if pdf_processor.page_to_image(file_path, page_num, img_path):
                        all_tasks.append(('image', img_path, file_path.stem))

        return all_tasks, source_tasks

    def process_chat_records(self, chat_files, output_folder, log_callback, batch_size=None, progress_callback=None):
        """处理聊天记录（委托给 ChatProcessor）"""
        self.chat_processor.process(
            chat_files, output_folder, log_callback, progress_callback,
            safe_rename_func=self.safe_rename
        )

    def process_transfer_records(self, transfer_files, output_folder, log_callback):
        """处理转账记录（委托给 TransferProcessor）"""
        self.transfer_processor.process(transfer_files, output_folder, log_callback)

    def generate_evidence_catalog_file(self, output_folder, log_callback):
        """生成证据目录文件"""
        if not self.case_info:
            log_callback("⚠️ 未保存案情信息，无法生成证据目录", "orange")
            return

        # 收集所有证据信息
        all_evidence = []
        for file in output_folder.rglob('*.*'):
            if file.is_file() and not file.name in [
                TRANSFER_EXCEL_NAME, EVIDENCE_CATALOG_NAME,
                LITIGATION_COMPLAINT_NAME, LEGAL_OPINION_NAME,
                EVIDENCE_CHECKLIST_NAME, CASE_INFO_FILE
            ]:
                # 提取文件分类（从文件名/文件夹名）
                category = "其他"
                if CHAT_SORT_FOLDER in str(file):
                    category = "聊天记录"
                elif "转账记录" in file.name or "转账记录统计" in str(file):
                    category = "转账记录"
                all_evidence.append({
                    "文件名": file.name,
                    "分类": category,
                    "核心内容": file.stem,
                    "补充备注": str(file.relative_to(output_folder))
                })

        if not all_evidence:
            log_callback("⚠️ 未检测到证据文件", "orange")
            return

        log_callback("\n📑 开始生成证据目录...")
        catalog_content = ai_client.generate_evidence_catalog(self.case_info, all_evidence)
        catalog_path = output_folder / EVIDENCE_CATALOG_NAME
        with open(catalog_path, 'w', encoding='utf-8') as f:
            f.write(catalog_content)
        log_callback(f"✅ 证据目录已生成：{EVIDENCE_CATALOG_NAME}", "green")

    def generate_litigation_complaint_file(self, output_folder, log_callback):
        """生成起诉状文件"""
        if not self.case_info:
            log_callback("⚠️ 未保存案情信息，无法生成起诉状", "orange")
            return

        # 收集所有证据信息
        all_evidence = []
        for file in output_folder.rglob('*.*'):
            if file.is_file() and not file.name in [
                TRANSFER_EXCEL_NAME, EVIDENCE_CATALOG_NAME,
                LITIGATION_COMPLAINT_NAME, LEGAL_OPINION_NAME,
                EVIDENCE_CHECKLIST_NAME, CASE_INFO_FILE
            ]:
                category = "其他"
                if CHAT_SORT_FOLDER in str(file):
                    category = "聊天记录"
                elif "转账记录" in file.name:
                    category = "转账记录"
                all_evidence.append({
                    "文件名": file.name,
                    "分类": category,
                    "核心内容": file.stem,
                    "补充备注": str(file.relative_to(output_folder))
                })

        log_callback("\n⚖️ 开始生成起诉状...")
        complaint_content = ai_client.generate_litigation_complaint(self.case_info, all_evidence)
        complaint_path = output_folder / LITIGATION_COMPLAINT_NAME
        with open(complaint_path, 'w', encoding='utf-8') as f:
            f.write(complaint_content)
        log_callback(f"✅ 起诉状已生成：{LITIGATION_COMPLAINT_NAME}", "green")

    def generate_legal_opinion_file(self, output_folder, log_callback):
        """生成代理意见与法律分析文件"""
        if not self.case_info:
            log_callback("⚠️ 未保存案情信息，无法生成代理意见", "orange")
            return

        # 收集所有证据信息
        all_evidence = []
        for file in output_folder.rglob('*.*'):
            if file.is_file() and not file.name in [
                TRANSFER_EXCEL_NAME, EVIDENCE_CATALOG_NAME,
                LITIGATION_COMPLAINT_NAME, LEGAL_OPINION_NAME,
                EVIDENCE_CHECKLIST_NAME, CASE_INFO_FILE
            ]:
                category = "其他"
                if CHAT_SORT_FOLDER in str(file):
                    category = "聊天记录"
                elif "转账记录" in file.name:
                    category = "转账记录"
                all_evidence.append({
                    "分类": category,
                    "核心内容": file.stem,
                    "补充备注": str(file.relative_to(output_folder))
                })

        log_callback("\n📜 开始生成代理意见与法律分析...")
        opinion_content = ai_client.generate_legal_opinion(self.case_info, all_evidence)
        opinion_path = output_folder / LEGAL_OPINION_NAME
        with open(opinion_path, 'w', encoding='utf-8') as f:
            f.write(opinion_content)
        log_callback(f"✅ 代理意见已生成：{LEGAL_OPINION_NAME}", "green")

    def generate_evidence_checklist_file(self, output_folder, log_callback):
        """生成证据清单文件"""
        if not self.case_info:
            log_callback("⚠️ 未保存案情信息，无法生成证据清单", "orange")
            return

        log_callback("\n📋 开始生成证据清单...")
        checklist_content = ai_client.generate_evidence_checklist(self.case_info)
        checklist_path = output_folder / EVIDENCE_CHECKLIST_NAME
        with open(checklist_path, 'w', encoding='utf-8') as f:
            f.write(checklist_content)
        log_callback(f"✅ 证据清单已生成：{EVIDENCE_CHECKLIST_NAME}", "green")

    def process_folder(self, source_folder, batch_size=10, auto_classify=True,
                       process_chat=False, process_transfer=False,
                       generate_evidence_catalog=False, generate_complaint=False,
                       generate_legal_opinion=False, generate_evidence_checklist=False,
                       log_callback=None, progress_callback=None,
                       output_folder_name="处理结果", case_info=None):
        """完整处理流程（含扩展功能）"""
        source = Path(source_folder)
        folder_name = output_folder_name
        output_folder = source / folder_name

        counter = 1
        while output_folder.exists():
            output_folder = source / f"{folder_name}_{counter}"
            counter += 1

        try:
            output_folder.mkdir(parents=True, exist_ok=True)
        except PermissionError:
            fallback_path = Path.home() / "Documents" / "归档猫" / source.name / folder_name
            counter = 1
            while fallback_path.exists():
                fallback_path = Path.home() / "Documents" / "归档猫" / source.name / f"{folder_name}_{counter}"
                counter += 1
            fallback_path.mkdir(parents=True, exist_ok=True)
            output_folder = fallback_path
            if log_callback:
                log_callback(f"⚠️ 原目录权限受限，已自动使用回退路径：{output_folder}", "orange")
        self.counter = {}
        self.evidence_counter = {}  # 重置证据编号计数器

        if case_info:
            self.save_case_info(case_info, output_folder)
        else:
            self.load_case_info(output_folder)

        if log_callback:
            log_callback(f"📂 输出文件夹: {folder_name}/")

        # 准备所有任务
        all_tasks, source_tasks = self.prepare_and_expand_tasks(source, output_folder)

        if log_callback:
            img_count = len([t for t, _, _ in source_tasks if t == 'image'])
            pdf_single = len([t for t, _, _ in source_tasks if t == 'pdf_single'])
            pdf_multi = len([t for t, _, _ in source_tasks if t == 'pdf_multi'])
            log_callback(f"  普通图片: {img_count} 张")
            log_callback(f"  单页PDF: {pdf_single} 个")
            for t, f, c in source_tasks:
                if t == 'pdf_multi':
                    log_callback(f"    - {f.name} ({c}页)")
            log_callback(f"✅ 准备完成！共 {len(all_tasks)} 个待识别项")
            log_callback(f"🔒 源文件 100% 未改动")

        total = len(all_tasks)
        if total == 0:
            return output_folder, [], []

        max_workers = 3
        classify_map = {}
        all_results = []
        chat_files = []
        transfer_files = []
        completed_count = [0]
        self._rename_lock = threading.Lock()

        if log_callback:
            log_callback(f"\n🚀 开始并发识别（{max_workers}个并发）...")

        def process_single_task(task_with_idx):
            idx, task = task_with_idx
            file_type, file_path = task[0], task[1]
            try:
                _, result, _ = ai_client.classify_single_image((idx, file_path))
                return (idx, file_path, result, None)
            except Exception as e:
                return (idx, file_path, {"分类": "其他", "核心内容": "识别失败", "补充备注": str(e)[:50], "置信度": "低"}, e)

        task_list = [(i, task) for i, task in enumerate(all_tasks)]
        future_to_idx = {}

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            for task_item in task_list:
                future = executor.submit(process_single_task, task_item)
                future_to_idx[future] = task_item[0]

            for future in as_completed(future_to_idx):
                try:
                    idx, file_path, result, error = future.result()

                    with self._rename_lock:
                        completed_count[0] += 1
                        current = completed_count[0]

                        if error:
                            if log_callback:
                                log_callback(f"  ❌ [{current}/{total}] {file_path.name} - 识别异常: {str(error)[:80]}", "red")
                        else:
                            if log_callback:
                                category = result.get('分类', '其他')
                                core = result.get('核心内容', '')
                                log_callback(f"  ✅ [{current}/{total}] {file_path.name} → {category} | {core}", "green")

                        new_name, category = self.generate_filename(result, file_path.suffix.lower())
                        final_name, final_path = self.safe_rename(file_path, new_name)

                        classify_map[str(final_path)] = category
                        all_results.append({
                            "文件名": final_name,
                            "分类": category,
                            "核心内容": result.get('核心内容'),
                            "补充备注": result.get('补充备注'),
                            "置信度": result.get('置信度')
                        })

                        if category == "聊天记录":
                            chat_files.append(final_path)
                        elif category == "转账记录":
                            transfer_files.append(final_path)

                    if progress_callback:
                        progress_callback(completed_count[0], total)

                except Exception as e:
                    with self._rename_lock:
                        completed_count[0] += 1
                    if log_callback:
                        log_callback(f"  ❌ 处理异常: {str(e)[:100]}", "red")

        # 自动归类
        if auto_classify and classify_map:
            if log_callback:
                log_callback("\n📂 正在按分类自动归类...")
            categories = set(classify_map.values())
            for cat in categories:
                (output_folder / cat).mkdir(exist_ok=True)

            for f_path_str, category in classify_map.items():
                f_path = Path(f_path_str)
                if f_path.exists() and f_path.parent == output_folder:
                    try:
                        f_path.rename(output_folder / category / f_path.name)
                    except:
                        pass

        # 扩展功能：处理聊天记录
        if process_chat:
            self.process_chat_records(chat_files, output_folder, log_callback)

        # 扩展功能：处理转账记录
        if process_transfer:
            self.process_transfer_records(transfer_files, output_folder, log_callback)

        # 扩展功能：生成证据目录
        if generate_evidence_catalog:
            self.generate_evidence_catalog_file(output_folder, log_callback)

        # 扩展功能：生成起诉状
        if generate_complaint:
            self.generate_litigation_complaint_file(output_folder, log_callback)

        # 扩展功能：生成代理意见
        if generate_legal_opinion:
            self.generate_legal_opinion_file(output_folder, log_callback)

        # 扩展功能：生成证据清单
        if generate_evidence_checklist:
            self.generate_evidence_checklist_file(output_folder, log_callback)

        # 记录处理历史
        statistics = {
            "total_files": len(all_tasks),
            "categories": self.evidence_counter,
            "chat_files": len(chat_files),
            "transfer_files": len(transfer_files)
        }
        
        options_used = {
            "batch_size": batch_size,
            "auto_classify": auto_classify,
            "process_chat": process_chat,
            "process_transfer": process_transfer,
            "generate_evidence_catalog": generate_evidence_catalog,
            "generate_complaint": generate_complaint,
            "generate_legal_opinion": generate_legal_opinion,
            "generate_evidence_checklist": generate_evidence_checklist
        }
        
        history_manager.add_record(
            source_folder=source_folder,
            output_folder=output_folder,
            statistics=statistics,
            options_used=options_used
        )
        
        return output_folder, all_tasks, all_results

    def process_files(self, file_list, output_base, batch_size=10, auto_classify=True,
                      process_chat=False, process_transfer=False,
                      generate_evidence_catalog=False, generate_complaint=False,
                      generate_legal_opinion=False, generate_evidence_checklist=False,
                      log_callback=None, progress_callback=None,
                      case_info=None):
        """
        处理指定的文件列表（而非整个文件夹）
        
        Args:
            file_list: List[Path] - 要处理的文件路径列表
            output_base: Path - 输出基础目录
            其他参数同 process_folder()
        
        Returns:
            (output_folder, all_tasks, all_results)
        """
        output_folder = Path(output_base)
        
        # 处理重名
        counter = 1
        base_name = output_folder.name
        parent = output_folder.parent
        while output_folder.exists():
            output_folder = parent / f"{base_name}_{counter}"
            counter += 1
        
        try:
            output_folder.mkdir(parents=True, exist_ok=True)
        except PermissionError:
            fallback_path = Path.home() / "Documents" / "归档猫" / "处理结果"
            counter = 1
            while fallback_path.exists():
                fallback_path = Path.home() / "Documents" / "归档猫" / f"处理结果_{counter}"
                counter += 1
            fallback_path.mkdir(parents=True, exist_ok=True)
            output_folder = fallback_path
            if log_callback:
                log_callback(f"⚠️ 原目录权限受限，已自动使用回退路径：{output_folder}", "orange")
        
        self.counter = {}
        self.evidence_counter = {}
        
        if case_info:
            self.save_case_info(case_info, output_folder)
        
        if log_callback:
            log_callback(f"📂 输出文件夹: {output_folder}")
        
        # 准备任务：复制文件到输出目录
        all_tasks = []
        source_tasks = []
        image_exts = {'.jpg', '.jpeg', '.png', '.webp', '.bmp'}
        
        for file_path in file_list:
            file_path = Path(file_path)
            if not file_path.exists() or not file_path.is_file():
                continue
            
            suffix = file_path.suffix.lower()
            
            if suffix in image_exts:
                # 复制图片（检查重名，存在则自动加序号避免覆盖）
                new_path = self._get_unique_target_path(output_folder, file_path.name)
                shutil.copy2(file_path, new_path)
                all_tasks.append(('image', new_path))
                source_tasks.append(('image', file_path, 1))

            elif suffix == '.pdf' and pdf_processor.has_fitz:
                page_count = pdf_processor.get_page_count(file_path)
                if page_count == 1:
                    # 单页PDF（检查重名，存在则自动加序号避免覆盖）
                    new_path = self._get_unique_target_path(output_folder, file_path.name)
                    shutil.copy2(file_path, new_path)
                    all_tasks.append(('pdf', new_path))
                    source_tasks.append(('pdf_single', file_path, 1))
                elif page_count > 1:
                    # 多页PDF，拆分为图片
                    subfolder = output_folder / file_path.stem
                    subfolder.mkdir(exist_ok=True)
                    for page_num in range(page_count):
                        img_name = f"{file_path.stem}_第{page_num + 1}页.png"
                        img_path = subfolder / img_name
                        if pdf_processor.page_to_image(file_path, page_num, img_path):
                            all_tasks.append(('image', img_path, file_path.stem))
                    source_tasks.append(('pdf_multi', file_path, page_count))
        
        if log_callback:
            img_count = len([t for t, _, _ in source_tasks if t == 'image'])
            pdf_single = len([t for t, _, _ in source_tasks if t == 'pdf_single'])
            pdf_multi = len([t for t, _, _ in source_tasks if t == 'pdf_multi'])
            log_callback(f"  普通图片: {img_count} 张")
            log_callback(f"  单页PDF: {pdf_single} 个")
            for t, f, c in source_tasks:
                if t == 'pdf_multi':
                    log_callback(f"    - {f.name} ({c}页)")
            log_callback(f"✅ 准备完成！共 {len(all_tasks)} 个待识别项")
        
        total = len(all_tasks)
        if total == 0:
            return output_folder, [], []
        
        # 并发识别
        max_workers = 3
        classify_map = {}
        all_results = []
        chat_files = []
        transfer_files = []
        completed_count = [0]
        self._rename_lock = threading.Lock()
        
        if log_callback:
            log_callback(f"\n🚀 开始并发识别（{max_workers}个并发）...")
        
        def process_single_task(task_with_idx):
            idx, task = task_with_idx
            file_type, file_path = task[0], task[1]
            try:
                _, result, _ = ai_client.classify_single_image((idx, file_path))
                return (idx, file_path, result, None)
            except Exception as e:
                return (idx, file_path, {"分类": "其他", "核心内容": "识别失败", "补充备注": str(e)[:50], "置信度": "低"}, e)
        
        task_list = [(i, task) for i, task in enumerate(all_tasks)]
        future_to_idx = {}
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            for task_item in task_list:
                future = executor.submit(process_single_task, task_item)
                future_to_idx[future] = task_item[0]
            
            for future in as_completed(future_to_idx):
                try:
                    idx, file_path, result, error = future.result()
                    
                    with self._rename_lock:
                        completed_count[0] += 1
                        current = completed_count[0]
                        
                        if error:
                            if log_callback:
                                log_callback(f"  ❌ [{current}/{total}] {file_path.name} - 识别异常: {str(error)[:80]}", "red")
                        else:
                            if log_callback:
                                category = result.get('分类', '其他')
                                core = result.get('核心内容', '')
                                log_callback(f"  ✅ [{current}/{total}] {file_path.name} → {category} | {core}", "green")
                        
                        new_name, category = self.generate_filename(result, file_path.suffix.lower())
                        final_name, final_path = self.safe_rename(file_path, new_name)
                        
                        classify_map[str(final_path)] = category
                        all_results.append({
                            "文件名": final_name,
                            "分类": category,
                            "核心内容": result.get('核心内容'),
                            "补充备注": result.get('补充备注'),
                            "置信度": result.get('置信度')
                        })
                        
                        if category == "聊天记录":
                            chat_files.append(final_path)
                        elif category == "转账记录":
                            transfer_files.append(final_path)
                    
                    if progress_callback:
                        progress_callback(completed_count[0], total)
                
                except Exception as e:
                    with self._rename_lock:
                        completed_count[0] += 1
                    if log_callback:
                        log_callback(f"  ❌ 处理异常: {str(e)[:100]}", "red")
        
        # 自动归类
        if auto_classify and classify_map:
            if log_callback:
                log_callback("\n📂 正在按分类自动归类...")
            categories = set(classify_map.values())
            for cat in categories:
                (output_folder / cat).mkdir(exist_ok=True)
            
            for f_path_str, category in classify_map.items():
                f_path = Path(f_path_str)
                if f_path.exists() and f_path.parent == output_folder:
                    try:
                        f_path.rename(output_folder / category / f_path.name)
                    except:
                        pass
        
        # 扩展功能
        if process_chat:
            self.process_chat_records(chat_files, output_folder, log_callback)
        
        if process_transfer:
            self.process_transfer_records(transfer_files, output_folder, log_callback)
        
        if generate_evidence_catalog:
            self.generate_evidence_catalog_file(output_folder, log_callback)
        
        if generate_complaint:
            self.generate_litigation_complaint_file(output_folder, log_callback)
        
        if generate_legal_opinion:
            self.generate_legal_opinion_file(output_folder, log_callback)
        
        if generate_evidence_checklist:
            self.generate_evidence_checklist_file(output_folder, log_callback)
        
        # 记录处理历史
        statistics = {
            "total_files": len(all_tasks),
            "categories": self.evidence_counter,
            "chat_files": len(chat_files),
            "transfer_files": len(transfer_files)
        }
        
        options_used = {
            "batch_size": batch_size,
            "auto_classify": auto_classify,
            "process_chat": process_chat,
            "process_transfer": process_transfer,
            "generate_evidence_catalog": generate_evidence_catalog,
            "generate_complaint": generate_complaint,
            "generate_legal_opinion": generate_legal_opinion,
            "generate_evidence_checklist": generate_evidence_checklist
        }
        
        history_manager.add_record(
            source_folder=str(file_list[0].parent) if file_list else "",
            output_folder=output_folder,
            statistics=statistics,
            options_used=options_used
        )
        
        return output_folder, all_tasks, all_results


classifier = FileClassifier()