# -*- coding: utf-8 -*-
"""
主窗口 - 百度网盘风格布局
左侧导航栏（AI功能 + 辅助功能 + 底部日志进度区） + 右侧内容区（文件管理器）
"""
from pathlib import Path
import os
import shutil
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTextEdit, QProgressBar, QFrame, QMessageBox,
    QDialog, QSizePolicy
)
from PySide6.QtGui import QTextCursor, QColor, QTextCharFormat, QFont, QIcon
from PySide6.QtCore import Qt, QSize

from app.file_manager import FileManagerWidget
from app.worker import ProcessWorker
from app.case_info_dialog import CaseInfoDialog
from app.history_dialog import HistoryDialog
from app.confirm_dialog import ConfirmDialog
from app.about_dialog import AboutDialog


STYLE_PATH = Path(__file__).parent / 'styles' / 'main.qss'

IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp', '.tiff'}
PDF_EXTS = {'.pdf'}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.case_info = None
        self.worker = None
        self.is_processing = False
        self.current_function = None
        self.last_output_folder = None
        self.init_ui()
        self.load_style()
        self.setWindowTitle("归档猫 - 律师证据智能处理工具")
        self.setMinimumSize(1000, 700)
        self.resize(1200, 800)

    def load_style(self):
        if STYLE_PATH.exists():
            with open(STYLE_PATH, 'r', encoding='utf-8') as f:
                self.setStyleSheet(f.read())

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ============ 左侧导航栏（含日志进度区） ============
        self.sidebar = self.create_sidebar()
        main_layout.addWidget(self.sidebar)

        # ============ 右侧内容区：文件管理器 ============
        self.content_area = QWidget()
        self.content_area.setObjectName("contentArea")
        content_layout = QVBoxLayout(self.content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self.file_manager = FileManagerWidget()
        self.file_manager.ai_process_requested.connect(self.on_ai_process_requested)
        self.file_manager.selection_changed.connect(self.on_selection_changed)
        content_layout.addWidget(self.file_manager, 1)

        main_layout.addWidget(self.content_area, 1)

    def create_sidebar(self) -> QFrame:
        """创建左侧导航栏"""
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(200)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Logo区
        logo_frame = QFrame()
        logo_frame.setObjectName("sidebarLogo")
        logo_frame.setFixedHeight(60)
        logo_layout = QHBoxLayout(logo_frame)
        logo_layout.setContentsMargins(16, 0, 16, 0)
        logo_label = QLabel("🐱 归档猫")
        logo_label.setObjectName("logoLabel")
        logo_label.setFont(QFont("Microsoft YaHei UI", 14, QFont.Bold))
        logo_layout.addWidget(logo_label)
        logo_layout.addStretch()
        layout.addWidget(logo_frame)

        # 分隔线
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setObjectName("sidebarSep")
        layout.addWidget(sep)

        # ---- 文件管理 ----
        section1_label = QLabel("  文件管理")
        section1_label.setObjectName("navSectionLabel")
        layout.addWidget(section1_label)

        self.nav_file_manager = self.create_nav_item("📁 全部文件", active=True)
        self.nav_file_manager.clicked.connect(lambda: self.switch_to_file_manager())
        layout.addWidget(self.nav_file_manager)

        # 分隔线
        sep2 = QFrame()
        sep2.setFixedHeight(1)
        sep2.setObjectName("sidebarSep")
        layout.addWidget(sep2)

        # ---- AI 功能 ----
        section2_label = QLabel("  AI 工具")
        section2_label.setObjectName("navSectionLabel")
        layout.addWidget(section2_label)

        self.nav_evidence = self.create_nav_item("📄 证据整理")
        self.nav_evidence.clicked.connect(lambda: self.on_nav_ai("证据整理", {'auto_classify': True}))
        layout.addWidget(self.nav_evidence)

        self.nav_chat = self.create_nav_item("💬 聊天时间排序")
        self.nav_chat.clicked.connect(lambda: self.on_nav_ai("聊天时间排序", {
            'auto_classify': True, 'process_chat': True
        }))
        layout.addWidget(self.nav_chat)

        self.nav_transfer = self.create_nav_item("💰 转账计算")
        self.nav_transfer.clicked.connect(lambda: self.on_nav_ai("转账计算", {
            'auto_classify': True, 'process_transfer': True
        }))
        layout.addWidget(self.nav_transfer)

        self.nav_complaint = self.create_nav_item("📝 起诉状")
        self.nav_complaint.clicked.connect(lambda: self.on_nav_ai("起诉状", {
            'auto_classify': True, 'generate_complaint': True
        }))
        layout.addWidget(self.nav_complaint)

        self.nav_checklist = self.create_nav_item("📑 证据准备清单")
        self.nav_checklist.clicked.connect(lambda: self.on_nav_ai("证据准备清单", {
            'auto_classify': True, 'generate_evidence_checklist': True
        }))
        layout.addWidget(self.nav_checklist)

        self.nav_analysis = self.create_nav_item("⚖️ AI案件分析")
        self.nav_analysis.clicked.connect(lambda: self.on_nav_ai("AI案件分析", {
            'auto_classify': True, 'generate_legal_opinion': True
        }))
        layout.addWidget(self.nav_analysis)

        # 分隔线
        sep3 = QFrame()
        sep3.setFixedHeight(1)
        sep3.setObjectName("sidebarSep")
        layout.addWidget(sep3)

        # ---- 辅助功能 ----
        section3_label = QLabel("  辅助功能")
        section3_label.setObjectName("navSectionLabel")
        layout.addWidget(section3_label)

        self.nav_case_info = self.create_nav_item("⚙️ 案件信息")
        self.nav_case_info.clicked.connect(self.show_case_info_dialog)
        layout.addWidget(self.nav_case_info)

        self.nav_history = self.create_nav_item("📋 历史记录")
        self.nav_history.clicked.connect(self.show_history)
        layout.addWidget(self.nav_history)

        self.nav_about = self.create_nav_item("🛠️ 定制开发")
        self.nav_about.clicked.connect(self.show_about)
        layout.addWidget(self.nav_about)

        # ============ 底部日志进度区 ============
        self.log_progress_widget = self.create_log_progress_widget()
        layout.addWidget(self.log_progress_widget)

        return sidebar

    def create_nav_item(self, text: str, active: bool = False) -> QPushButton:
        """创建导航项按钮"""
        btn = QPushButton(text)
        btn.setObjectName("navItemActive" if active else "navItem")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setCheckable(True)
        btn.setChecked(active)
        return btn

    def create_log_progress_widget(self) -> QFrame:
        """创建左下角内嵌式日志进度区"""
        widget = QFrame()
        widget.setObjectName("logProgressWidget")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # 顶部工具栏：取消、清空、打开结果
        toolbar = QFrame()
        toolbar.setObjectName("logToolbar")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)
        toolbar_layout.setSpacing(4)

        self.cancel_btn = QPushButton("⏹ 取消")
        self.cancel_btn.setObjectName("logToolBtn")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.cancel_process)
        self.cancel_btn.setEnabled(False)
        toolbar_layout.addWidget(self.cancel_btn)

        clear_btn = QPushButton("🗑 清空")
        clear_btn.setObjectName("logToolBtn")
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.clicked.connect(self.clear_log)
        toolbar_layout.addWidget(clear_btn)

        self.open_result_btn = QPushButton("📂 结果")
        self.open_result_btn.setObjectName("logToolBtn")
        self.open_result_btn.setCursor(Qt.PointingHandCursor)
        self.open_result_btn.clicked.connect(self.open_output_folder)
        self.open_result_btn.setEnabled(False)
        toolbar_layout.addWidget(self.open_result_btn)

        layout.addWidget(toolbar)

        # 日志显示框
        self.log_text = QTextEdit()
        self.log_text.setObjectName("logTextEditCompact")
        self.log_text.setReadOnly(True)
        self.log_text.setFixedHeight(120)
        layout.addWidget(self.log_text, 1)

        # 进度条 + 状态文本
        progress_frame = QFrame()
        progress_frame.setObjectName("progressFrameCompact")
        progress_layout = QHBoxLayout(progress_frame)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        progress_layout.setSpacing(6)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        progress_layout.addWidget(self.progress_bar, 1)

        self.progress_label = QLabel("就绪")
        self.progress_label.setObjectName("progressLabelCompact")
        self.progress_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.progress_label.setFixedWidth(50)
        progress_layout.addWidget(self.progress_label)

        layout.addWidget(progress_frame)

        return widget

    # ============ 导航切换 ============

    def switch_to_file_manager(self):
        """切换到文件管理器（保留接口兼容，当前已无需切换页面）"""
        self._set_active_nav(self.nav_file_manager)

    def _set_active_nav(self, active_btn):
        """设置导航栏激活状态"""
        for btn in [self.nav_file_manager, self.nav_evidence, self.nav_chat,
                    self.nav_transfer, self.nav_complaint, self.nav_checklist,
                    self.nav_analysis, self.nav_case_info, self.nav_history,
                    self.nav_about]:
            btn.setChecked(False)
            btn.setObjectName("navItem")
        active_btn.setChecked(True)
        active_btn.setObjectName("navItemActive")
        # 刷新样式
        self.sidebar.style().unpolish(active_btn)
        self.sidebar.style().polish(active_btn)

    # ============ AI功能处理 ============

    def on_nav_ai(self, function_name: str, options: dict):
        """左侧导航栏AI按钮点击（支持文件夹，多选时分别处理）"""
        if self.is_processing:
            QMessageBox.warning(self, "提示", "正在处理中，请等待当前任务完成...")
            return

        # 获取原始选中项（包含文件夹）
        selected_items = self.file_manager.selected_files.copy()

        if not selected_items:
            QMessageBox.information(
                self, "提示",
                "请先在文件管理区域中选择要处理的文件或文件夹。\n\n"
                "操作方式：\n"
                "• 单击选择文件或文件夹\n"
                "• Ctrl+点击 多选\n"
                "• Shift+点击 连续选择\n"
                "• 右键菜单 → AI处理"
            )
            return

        # 文档生成功能需要案件信息
        if function_name in ("起诉状", "证据准备清单", "AI案件分析"):
            if not self.case_info or not self.case_info.strip():
                QMessageBox.warning(self, "提示", "请先填写案件信息！")
                self.show_case_info_dialog()
                if not self.case_info or not self.case_info.strip():
                    return

        # 分别处理每个选中项（文件夹递归展开，文件直接处理）
        for item in selected_items:
            if item.is_file():
                self.start_ai_process([item], options, function_name)
            elif item.is_dir():
                # 文件夹：递归获取所有文件
                files = self.file_manager._get_all_files_recursive(item)
                if files:
                    self.start_ai_process(files, options, function_name)
                else:
                    QMessageBox.information(self, "提示", f"文件夹 {item.name} 中没有文件")

    def on_ai_process_requested(self, function_name: str, file_list: list):
        """文件管理器右键菜单AI处理请求（支持文件夹，多选时分别处理）"""
        if self.is_processing:
            QMessageBox.warning(self, "提示", "正在处理中，请等待当前任务完成...")
            return

        if not file_list:
            return

        # 文档生成功能需要案件信息
        if function_name in ("起诉状", "证据准备清单", "AI案件分析"):
            if not self.case_info or not self.case_info.strip():
                QMessageBox.warning(self, "提示", "请先填写案件信息！")
                self.show_case_info_dialog()
                if not self.case_info or not self.case_info.strip():
                    return

        options_map = {
            "证据整理": {'auto_classify': True},
            "聊天时间排序": {'auto_classify': True, 'process_chat': True},
            "转账计算": {'auto_classify': True, 'process_transfer': True},
            "起诉状": {'auto_classify': True, 'generate_complaint': True},
            "证据准备清单": {'auto_classify': True, 'generate_evidence_checklist': True},
            "AI案件分析": {'auto_classify': True, 'generate_legal_opinion': True},
        }
        options = options_map.get(function_name, {'auto_classify': True})

        # 分别处理每个选中项（文件夹递归展开，文件直接处理）
        for item in file_list:
            if item.is_file():
                self.start_ai_process([item], options, function_name)
            elif item.is_dir():
                # 文件夹：递归获取所有文件
                files = self.file_manager._get_all_files_recursive(item)
                if files:
                    self.start_ai_process(files, options, function_name)
                else:
                    QMessageBox.information(self, "提示", f"文件夹 {item.name} 中没有文件")

    def start_ai_process(self, file_list: list, options: dict, function_name: str):
        """启动AI处理"""
        # 显示确认对话框
        dialog = ConfirmDialog(file_list, function_name, self)
        if dialog.exec() != QDialog.Accepted:
            return

        self.current_function = function_name

        # 重置进度和日志
        self.progress_bar.setValue(0)
        self.progress_label.setText("准备")
        self.cancel_btn.setEnabled(True)
        self.open_result_btn.setEnabled(False)
        self.is_processing = True

        self.append_log("", "")
        self.append_log("=" * 40, "#4e5969")
        self.append_log(f"🚀 开始{function_name}", "#2c3e50")
        self.append_log(f"📎 共 {len(file_list)} 个文件", "#4e5969")

        case_info = self.case_info if function_name in ("起诉状", "证据准备清单", "AI案件分析") else None
        if case_info:
            self.append_log("📝 使用案件信息", "#f39c12")

        self.worker = ProcessWorker(file_list, options, case_info)
        self.worker.log_signal.connect(self.append_log)
        self.worker.progress_signal.connect(self.update_progress)
        self.worker.finished_signal.connect(self.process_finished)
        self.worker.start()

    # ============ 处理控制 ============

    def cancel_process(self):
        if self.worker and self.is_processing:
            if QMessageBox.question(self, "确认", "确定要取消当前处理吗？",
                                   QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
                self.worker.quit()
                self.is_processing = False
                self.cancel_btn.setEnabled(False)
                self.progress_bar.setValue(0)
                self.progress_label.setText("已取消")
                self.append_log("⏹ 处理已取消", "#f39c12")

    def append_log(self, message, color="#f2f3f5"):
        if not message:
            self.log_text.append("")
            return
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        cursor = self.log_text.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(message + "\n", fmt)
        self.log_text.setTextCursor(cursor)
        self.log_text.ensureCursorVisible()

    def update_progress(self, current, total):
        if total > 0:
            percent = int((current / total) * 100)
            self.progress_bar.setValue(percent)
            self.progress_label.setText(f"{percent}%")

    def process_finished(self, success, result):
        self.is_processing = False
        self.cancel_btn.setEnabled(False)

        if success:
            self.last_output_folder = result
            self.progress_bar.setValue(100)
            self.progress_label.setText("完成")
            self.open_result_btn.setEnabled(True)
            self.append_log("", "")
            self.append_log(f"✅ 任务完成！", "#27ae60")
            self.append_log(f"📂 结果: {result}", "#27ae60")

            # 记录历史
            if self.current_function:
                HistoryDialog.add_record(
                    self.current_function,
                    result,
                    result
                )
                self.append_log("💾 已保存历史", "#3498db")

            # 刷新文件管理器
            self.file_manager.refresh()
        else:
            self.progress_bar.setValue(0)
            self.progress_label.setText("失败")
            self.append_log("❌ 处理失败", "#e74c3c")

    # ============ 辅助功能 ============

    def show_case_info_dialog(self):
        dialog = CaseInfoDialog(self)
        if self.case_info:
            parts = self.case_info.split('\n')
            for part in parts:
                if part.startswith('原告：'):
                    dialog.plaintiff_edit.setText(part[3:].strip())
                elif part.startswith('被告：'):
                    dialog.defendant_edit.setText(part[3:].strip())
                elif part.startswith('案由：'):
                    dialog.cause_edit.setText(part[3:].strip())
                elif part.startswith('案情描述：'):
                    dialog.desc_edit.setPlainText(part[5:].strip())

        if dialog.exec() == QDialog.Accepted:
            self.case_info = dialog.get_case_info()
            if self.case_info.strip():
                QMessageBox.information(self, "提示", "✅ 案件信息已保存")

    def show_history(self):
        dialog = HistoryDialog(self)
        dialog.exec()

    def show_about(self):
        dialog = AboutDialog(self)
        dialog.exec()

    def open_output_folder(self):
        if self.last_output_folder and os.path.exists(self.last_output_folder):
            os.startfile(self.last_output_folder)
        else:
            QMessageBox.warning(self, "提示", "没有找到处理结果文件夹")

    def clear_log(self):
        self.log_text.clear()

    def on_selection_changed(self, files):
        """文件管理器选中变化"""
        pass  # 可扩展：更新状态栏等
