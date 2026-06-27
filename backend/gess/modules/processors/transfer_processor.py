# -*- coding: utf-8 -*-
"""
transfer_processor.py - 转账记录处理模块
从 classifier.py 提取的转账记录处理逻辑

功能说明：
- 逐张调用AI识别转账截图中的全部转账条目（一张图可能含多条转账）
- 整理成表格数据，生成Excel文件
- 自动统计总金额、支出总额、收入总额
- 支出标红、收入标绿，方便律师快速查看
"""
import pandas as pd
from pathlib import Path
from openpyxl.styles import PatternFill, Font

from gess.config import TRANSFER_EXCEL_NAME


class TransferProcessor:
    """转账记录处理器"""

    def __init__(self, ai_client):
        self.ai = ai_client

    def process(self, transfer_files, output_folder, log_callback):
        """
        处理转账记录：逐张AI识别 → 整理数据 → 生成Excel表格（含合计行）

        Args:
            transfer_files: 转账记录图片路径列表
            output_folder: 输出文件夹
            log_callback: 日志回调函数
        """
        if not transfer_files:
            log_callback("⚠️ 未检测到转账记录文件", "orange")
            return

        total = len(transfer_files)
        log_callback(f"\n💰 开始逐张识别 {total} 个转账记录文件...")

        # 逐张识别，收集所有转账条目
        all_records = []  # 存放所有转账记录（一张图可能产生多条）
        failed_count = 0   # 识别失败的图片数量

        for i, file_path in enumerate(transfer_files, 1):
            log_callback(f"  [{i}/{total}] {file_path.name}")

            try:
                # 调用AI逐张识别（返回的是列表，一张图可能含多条转账）
                records = self.ai.extract_single_transfer(file_path)

                if not records:
                    # AI返回空列表，算作识别失败
                    failed_count += 1
                    log_callback(f"    ❌ 未识别到转账记录", "red")
                    continue

                # 展开一张图的多条转账记录
                for record in records:
                    # 补全来源文件信息（AI返回的来源文件可能是空字符串）
                    if not record.get("来源文件"):
                        record["来源文件"] = file_path.name
                    all_records.append(record)

                log_callback(f"    ✅ 识别到 {len(records)} 条转账记录", "green")

            except Exception as e:
                failed_count += 1
                log_callback(f"    ❌ 识别异常: {str(e)[:80]}", "red")

        # 检查是否有数据
        if not all_records:
            log_callback("❌ 所有转账记录均识别失败，未生成Excel表格", "red")
            return

        # 整理数据：把AI返回的字段转成表格列
        data = []
        total_amount = 0.0       # 所有金额绝对值合计
        expense_total = 0.0      # 支出总额
        income_total = 0.0       # 收入总额

        for idx, record in enumerate(all_records, 1):
            # 金额转浮点数（容错：可能是字符串、空值）
            try:
                amount = float(record.get("金额(元)", 0) or 0)
            except (ValueError, TypeError):
                amount = 0.0

            record_type = str(record.get("类型", "未知"))
            status = str(record.get("状态", "未知"))

            total_amount += abs(amount)

            # 按类型统计（支出/收入，退款不计入收支）
            if record_type == "支出":
                expense_total += amount
            elif record_type == "收入":
                income_total += amount

            data.append({
                "序号": idx,
                "类型": record_type,
                "对方": str(record.get("对方", "未知")),
                "金额(元)": round(amount, 2),
                "状态": status,
                "时间": str(record.get("时间", "未知")),
                "来源文件": str(record.get("来源文件", "")),
                "备注": str(record.get("备注", ""))
            })

        # 生成Excel文件
        excel_path = output_folder / TRANSFER_EXCEL_NAME
        df = pd.DataFrame(data)

        # 添加合计行：支出合计、收入合计、总计（三行）
        sum_rows = pd.DataFrame([
            {
                "序号": "-",
                "类型": "支出合计",
                "对方": "-",
                "金额(元)": round(expense_total, 2),
                "状态": "-",
                "时间": "-",
                "来源文件": "-",
                "备注": "所有支出类型转账金额合计"
            },
            {
                "序号": "-",
                "类型": "收入合计",
                "对方": "-",
                "金额(元)": round(income_total, 2),
                "状态": "-",
                "时间": "-",
                "来源文件": "-",
                "备注": "所有收入类型转账金额合计"
            },
            {
                "序号": "-",
                "类型": "总计",
                "对方": "-",
                "金额(元)": round(total_amount, 2),
                "状态": "-",
                "时间": "-",
                "来源文件": "-",
                "备注": "所有转账金额绝对值合计"
            }
        ])
        df = pd.concat([df, sum_rows], ignore_index=True)

        # 写入Excel
        df.to_excel(excel_path, index=False, engine='openpyxl')

        # 应用条件格式：支出行标红、收入行标绿、合计行加粗黄底
        self._apply_conditional_format(excel_path, len(data))

        # 输出统计日志
        log_callback(f"✅ 转账记录统计完成！", "green")
        log_callback(f"📊 统计表格已生成：{TRANSFER_EXCEL_NAME}", "blue")
        log_callback(f"💰 转账总金额（绝对值）：{total_amount:.2f} 元", "green")
        log_callback(f"📉 支出总额：{expense_total:.2f} 元", "red")
        log_callback(f"📈 收入总额：{income_total:.2f} 元", "green")
        if failed_count > 0:
            log_callback(f"⚠️ {failed_count} 张图片识别失败，未计入统计", "orange")

    def _apply_conditional_format(self, excel_path, data_row_count):
        """
        给Excel应用条件格式：
        - 支出类型的行：整行标浅红底色
        - 收入类型的行：整行标浅绿底色
        - 合计行：加粗浅黄底色

        Args:
            excel_path: Excel文件路径
            data_row_count: 数据行数（不含合计行）
        """
        try:
            from openpyxl import load_workbook

            wb = load_workbook(excel_path)
            ws = wb.active

            # 颜色定义
            expense_fill = PatternFill(start_color="FFCDD2", end_color="FFCDD2", fill_type="solid")  # 浅红
            income_fill = PatternFill(start_color="C8E6C9", end_color="C8E6C9", fill_type="solid")    # 浅绿
            sum_fill = PatternFill(start_color="FFF9C4", end_color="FFF9C4", fill_type="solid")      # 浅黄
            sum_font = Font(bold=True)

            # 遍历数据行（第1行是表头，从第2行开始）
            for row_idx in range(2, ws.max_row + 1):
                # B列是"类型"
                cell_type = ws.cell(row=row_idx, column=2).value

                if cell_type == "支出":
                    for col_idx in range(1, ws.max_column + 1):
                        ws.cell(row=row_idx, column=col_idx).fill = expense_fill
                elif cell_type == "收入":
                    for col_idx in range(1, ws.max_column + 1):
                        ws.cell(row=row_idx, column=col_idx).fill = income_fill
                elif cell_type in ("支出合计", "收入合计", "总计"):
                    for col_idx in range(1, ws.max_column + 1):
                        cell = ws.cell(row=row_idx, column=col_idx)
                        cell.fill = sum_fill
                        cell.font = sum_font

            # 自动调整列宽（中文字符按2个宽度计算）
            for col in ws.columns:
                max_length = 0
                col_letter = col[0].column_letter
                for cell in col:
                    try:
                        cell_len = len(str(cell.value)) if cell.value else 0
                        if cell_len > max_length:
                            max_length = cell_len
                    except:
                        pass
                # 中文字符宽度按2计算，最大限制40
                adjusted_width = min(max_length * 2 + 2, 40)
                ws.column_dimensions[col_letter].width = max(adjusted_width, 10)

            wb.save(excel_path)

        except Exception as e:
            # 条件格式失败不影响主流程，只记日志
            print(f"[TransferProcessor] 条件格式应用失败: {e}")
