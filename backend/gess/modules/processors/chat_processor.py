"""
chat_processor.py - 聊天记录处理模块
从 classifier.py 提取的聊天记录处理逻辑
"""
import json
import re
from pathlib import Path
from datetime import datetime

from gess.modules.utils.text_utils import clean_text, clean_for_match, longest_common_substring_len
from gess.modules.utils.time_parser import parse_time, adjust_time
from gess.config import CHAT_SORT_FOLDER


class ChatProcessor:
    """聊天记录处理器"""

    def __init__(self, ai_client):
        self.ai = ai_client

    def process(self, chat_files, output_folder, log_callback, progress_callback=None,
                batch_size=None, safe_rename_func=None):
        """处理聊天记录：逐张AI识别 → 排序 → 上下文匹配 → 重命名 → 分类

        batch_size 参数保留兼容但不再使用，改为写死单张处理。
        支持断点续传：每张图完成后写入 checkpoint，中断后重新打开可续传。
        """
        if not chat_files:
            log_callback("⚠️ 未检测到聊天记录文件", "orange")
            return

        total = len(chat_files)

        # ---- 断点续传：检查是否有上次未完成的 checkpoint ----
        checkpoint = self._load_checkpoint(output_folder)
        has_time = []
        no_time = []
        start_idx = 0
        resumed_count = 0

        if checkpoint and checkpoint.get("total") == total:
            done_files = set()
            for p in checkpoint.get("processed", []):
                fn = p.get("file", "")
                if p.get("status") == "done":
                    done_files.add(fn)
                    info = p.get("info", {})
                    info["文件路径"] = output_folder / fn
                    if info.get("有时间标记") == "是" and info.get("时间", "无") != "无":
                        has_time.append(info)
                    else:
                        no_time.append(info)

            for i, f in enumerate(chat_files):
                if f.name not in done_files:
                    start_idx = i
                    break

            resumed_count = len(has_time) + len(no_time)
            if start_idx < total:
                log_callback(f"🔄 检测到上次中断，已完成 {start_idx}/{total} 张，从第 {start_idx + 1} 张继续...", "blue")
            else:
                log_callback(f"✅ 上次已全部完成，共 {resumed_count} 张已识别，直接进入处理阶段...", "blue")
                if progress_callback:
                    progress_callback(total, total)
                self._finish_processing(chat_files, has_time, no_time, output_folder, log_callback, safe_rename_func)
                self._clean_checkpoint(output_folder)
                return
        else:
            log_callback(f"\n📱 开始逐张识别聊天记录（共 {total} 张）...")

        # ---- Phase 1: 逐张AI识别 ----
        for i in range(start_idx, total):
            file_path = chat_files[i]
            log_callback(f"  [{i + 1}/{total}] {file_path.name}")

            result = self.ai.extract_single_chat(file_path)

            # 记录识别结果
            info = {
                "文件路径": file_path,
                "时间": result.get("时间", "无"),
                "核心内容": result.get("核心内容", ""),
                "全部聊天": result.get("全部聊天", ""),
                "有时间标记": result.get("有时间标记", "否")
            }

            if info["有时间标记"] == "是" and info["时间"] != "无":
                has_time.append(info)
                log_callback(f"    ✅ 时间: {info['时间']} | 内容: {info['核心内容']}", "green")
            else:
                no_time.append(info)
                log_callback(f"    ⚠️ 无明确时间 | 内容: {info['核心内容']}", "orange")

            # 保存 checkpoint
            self._save_checkpoint(output_folder, total, i + 1, file_path.name, "done", info)

            if progress_callback:
                progress_callback(i + 1, total)

        log_callback(f"\n📊 识别完成：{len(has_time)} 张有时间，{len(no_time)} 张无时间")

        # ---- Phase 2: 完成处理（排序、匹配、重命名） ----
        self._finish_processing(chat_files, has_time, no_time, output_folder, log_callback, safe_rename_func)

        # 清理 checkpoint
        self._clean_checkpoint(output_folder)

    def _finish_processing(self, chat_files, has_time, no_time, output_folder, log_callback, safe_rename_func=None):
        """完成聊天记录处理：修复文件路径 → 上下文匹配 → 排序 → 重命名 → 汇总"""
        # 修复文件路径
        name_to_file = {f.name: f for f in chat_files}
        for info in has_time:
            if info.get("文件路径") is None:
                for f in chat_files:
                    if f.name not in [i.get("文件路径", Path(".")).name for i in has_time if i.get("文件路径")]:
                        info["文件路径"] = f
                        break

        for info in no_time:
            if info.get("文件路径") is None:
                for f in chat_files:
                    already_used = False
                    for h in has_time:
                        if h.get("文件路径") and h["文件路径"].name == f.name:
                            already_used = True
                            break
                    for n in no_time:
                        if n.get("文件路径") and n["文件路径"].name == f.name:
                            already_used = True
                            break
                    if not already_used:
                        info["文件路径"] = f
                        break

        # Phase 2a: has_time 之间上下文匹配
        if len(has_time) >= 2:
            self._match_has_time_pairs(has_time, log_callback)

        # Phase 2b: 本地上下文匹配
        if no_time and has_time:
            matched_count = self._match_chat_context(has_time, no_time, log_callback)
            if matched_count > 0:
                log_callback(f"🔍 上下文匹配完成：自动归类 {matched_count} 张，仍需人工处理 {len(no_time)} 张", "blue")

        # 排序并重命名
        if has_time:
            has_time_sorted = sorted(has_time, key=lambda item: parse_time(item.get('时间', '')))

            chat_folder = output_folder / CHAT_SORT_FOLDER
            chat_folder.mkdir(exist_ok=True)
            no_time_folder = chat_folder / "待人工处理（无明确时间）"
            no_time_folder.mkdir(exist_ok=True)

            group_counter = {}
            log_callback(f"✅ 识别到 {len(has_time_sorted)} 个有时间的聊天记录，开始排序重命名...")
            for idx, info in enumerate(has_time_sorted, 1):
                file_path = info.get('文件路径')
                if file_path is None or not file_path.exists():
                    log_callback(f"  ⚠️ 文件不存在，跳过: {info.get('核心内容', '未知')}", "orange")
                    continue

                time_str = format_time_for_filename(info.get('时间', '无'))
                content = clean_text(info.get('核心内容', ''))[:5]

                group_id = info.get("_关联组ID", "")
                if group_id:
                    if group_id not in group_counter:
                        group_counter[group_id] = 0
                    group_counter[group_id] += 1
                    group_suffix = chr(96 + group_counter[group_id])
                else:
                    group_suffix = ""

                match_type = info.get("_匹配类型", "")
                if "上下文匹配" in match_type:
                    tag = "（上下文匹配）"
                elif "内容匹配" in match_type:
                    tag = "（内容匹配）"
                elif "AI语义推测" in match_type:
                    tag = "（语义推测）"
                elif match_type:
                    tag = f"（{match_type}）"
                else:
                    tag = "（精准时间）"

                new_name = f"{idx:03d}{group_suffix}_{time_str}_{content}{tag}{file_path.suffix}"

                import shutil
                shutil.copy2(file_path, chat_folder / file_path.name)
                if safe_rename_func:
                    safe_rename_func(chat_folder / file_path.name, new_name)

                log_callback(f"  📝 {new_name}", "green")

            # 处理无时间的文件
            if no_time:
                log_callback(f"⚠️ 识别到 {len(no_time)} 个无明确时间的聊天记录，复制至待人工处理文件夹...")
                for info in no_time:
                    file_path = info.get('文件路径')
                    if file_path is None or not file_path.exists():
                        continue
                    new_name = f"待人工处理_{file_path.name}"
                    import shutil
                    shutil.copy2(file_path, no_time_folder / file_path.name)
                    if safe_rename_func:
                        safe_rename_func(no_time_folder / file_path.name, new_name)
                    log_callback(f"  📝 {new_name}", "orange")

            # 生成汇总文档
            self._generate_summary(chat_folder, has_time_sorted, no_time, log_callback)

    def _match_has_time_pairs(self, has_time, log_callback):
        """对有时间的截图进行两两上下文匹配，发现连续截图的关系"""
        # 按时间排序
        has_time_sorted = sorted(has_time, key=lambda item: parse_time(item.get('时间', '')))

        for i in range(len(has_time_sorted) - 1):
            curr = has_time_sorted[i]
            next_item = has_time_sorted[i + 1]

            curr_chat = clean_for_match(curr.get('全部聊天', ''))
            next_chat = clean_for_match(next_item.get('全部聊天', ''))

            if not curr_chat or not next_chat:
                continue

            # 计算最长公共子串
            lcs_len = longest_common_substring_len(curr_chat, next_chat)
            min_len = min(len(curr_chat), len(next_chat))
            overlap_ratio = lcs_len / min_len if min_len > 0 else 0

            # 如果重叠度超过阈值，标记为关联组
            if overlap_ratio > 0.3:
                group_id = f"group_{i}"
                curr["_关联组ID"] = group_id
                next_item["_关联组ID"] = group_id
                curr["_匹配类型"] = "上下文匹配"
                next_item["_匹配类型"] = "上下文匹配"

    def _match_chat_context(self, has_time, no_time, log_callback):
        """对无时间截图进行上下文匹配"""
        matched_count = 0

        for no_time_item in no_time[:]:
            no_chat = clean_for_match(no_time_item.get('全部聊天', ''))
            if not no_chat:
                continue

            best_match = None
            best_ratio = 0

            for has_time_item in has_time:
                has_chat = clean_for_match(has_time_item.get('全部聊天', ''))
                if not has_chat:
                    continue

                lcs_len = longest_common_substring_len(no_chat, has_chat)
                min_len = min(len(no_chat), len(has_chat))
                ratio = lcs_len / min_len if min_len > 0 else 0

                if ratio > best_ratio:
                    best_ratio = ratio
                    best_match = has_time_item

            if best_match and best_ratio > 0.3:
                no_time_item["_关联组ID"] = best_match.get("_关联组ID", "")
                no_time_item["_匹配类型"] = "内容匹配"
                no_time_item["时间"] = adjust_time(best_match.get("时间", ""), -1)
                matched_count += 1

        return matched_count

    def _generate_summary(self, chat_folder, has_time_sorted, no_time, log_callback):
        """生成聊天记录汇总文档"""
        summary_file = chat_folder / "聊天记录汇总.txt"
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write("===== 聊天记录按时间排序汇总 =====\n")

            groups = {}
            no_group = []
            for info in has_time_sorted:
                gid = info.get("_关联组ID", "")
                if gid:
                    groups.setdefault(gid, []).append(info)
                else:
                    no_group.append(info)

            idx = 1
            for gid, group_items in sorted(groups.items()):
                f.write(f"\n【关联组 {gid}】\n")
                for info in group_items:
                    time_str = info.get('时间', '无')
                    content = info.get('核心内容', '')
                    f.write(f"{idx}. 时间：{time_str} | 内容：{content}\n")
                    idx += 1

            if no_group:
                f.write("\n【独立记录】\n")
                for info in no_group:
                    time_str = info.get('时间', '无')
                    content = info.get('核心内容', '')
                    f.write(f"{idx}. 时间：{time_str} | 内容：{content}\n")
                    idx += 1

            if no_time:
                f.write(f"\n【待人工处理（无明确时间）】共 {len(no_time)} 张\n")

        log_callback(f"  📝 汇总文档已生成: {summary_file.name}", "green")

    # ---- Checkpoint 方法 ----
    def _checkpoint_path(self, output_folder):
        return output_folder / ".chat_checkpoint.json"

    def _save_checkpoint(self, output_folder, total, processed_count, file_name, status, info):
        """保存断点续传记录（累积保存所有已处理记录）

        修复说明：
        1. info 里的 Path 对象必须转成字符串，否则 json.dump 会报错导致存不进去
        2. 改成累积保存：先读取已有记录，追加/更新当前记录，再写回文件
           （原代码只存当前一条，覆盖了之前所有记录，断点续传只能恢复1张）
        """
        # 先读取已有的 checkpoint（累积保存）
        checkpoint = self._load_checkpoint(output_folder)
        if not checkpoint or checkpoint.get("total") != total:
            checkpoint = {"total": total, "processed_count": 0, "processed": []}

        # 把 info 里的 Path 对象转成字符串（JSON不支持Path对象）
        serializable_info = {}
        for k, v in info.items():
            if isinstance(v, Path):
                serializable_info[k] = str(v)
            else:
                serializable_info[k] = v

        # 按 file_name 去重更新（避免同一张图重复记录）
        # 先移除已有的同名记录，再追加新记录
        checkpoint["processed"] = [
            p for p in checkpoint.get("processed", [])
            if p.get("file") != file_name
        ]
        checkpoint["processed"].append({
            "file": file_name,
            "status": status,
            "info": serializable_info
        })
        checkpoint["processed_count"] = processed_count

        try:
            with open(self._checkpoint_path(output_folder), 'w', encoding='utf-8') as f:
                json.dump(checkpoint, f, ensure_ascii=False, indent=2)
        except Exception as e:
            # 保存失败不影响主流程，只记日志
            print(f"[ChatProcessor] checkpoint保存失败: {e}")

    def _load_checkpoint(self, output_folder):
        path = self._checkpoint_path(output_folder)
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return None
        return None

    def _clean_checkpoint(self, output_folder):
        path = self._checkpoint_path(output_folder)
        if path.exists():
            try:
                path.unlink()
            except Exception:
                pass


def format_time_for_filename(time_str):
    """格式化时间为文件名格式"""
    if not time_str or time_str in ("无", "未知"):
        return "未知时间"
    dt = parse_time(time_str)
    if dt.year == 9999:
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
