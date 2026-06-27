import json
import shutil
from pathlib import Path
from datetime import datetime
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QWidget, QMessageBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


HISTORY_FILE = Path(__file__).resolve().parent.parent / "config" / "history.json"


class HistoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("处理历史记录")
        self.setMinimumSize(750, 450)
        self.setModal(True)
        self.history = self.load_history()
        self.init_ui()

    def load_history(self):
        if HISTORY_FILE.exists():
            try:
                with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def save_history(self):
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title = QLabel("📋 处理历史记录")
        title.setFont(QFont("Microsoft YaHei UI", 14, QFont.Bold))
        title.setStyleSheet("color: #1d2129;")
        header.addWidget(title)
        header.addStretch()

        clear_all_btn = QPushButton("清空全部")
        clear_all_btn.setCursor(Qt.PointingHandCursor)
        clear_all_btn.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #e74c3c;
                border: 1px solid #e74c3c;
                border-radius: 6px;
                padding: 6px 16px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #fff5f5;
            }
        """)
        clear_all_btn.clicked.connect(self.clear_all)
        header.addWidget(clear_all_btn)
        layout.addLayout(header)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget {
                border: 1px solid #e5e6eb;
                border-radius: 8px;
                background-color: #ffffff;
                padding: 8px;
            }
            QListWidget::item {
                padding: 12px;
                border-radius: 6px;
                margin-bottom: 8px;
                background-color: #f7f8fa;
                min-height: 40px;
            }
            QListWidget::item:hover {
                background-color: #e8f0ff;
            }
        """)
        layout.addWidget(self.list_widget, 1)

        self.render_list()

        footer = QHBoxLayout()
        footer.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.setFixedSize(100, 36)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #f2f3f5;
                color: #4e5969;
                border: none;
                border-radius: 6px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #e5e6eb;
            }
        """)
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        layout.addLayout(footer)

    def render_list(self):
        self.list_widget.clear()
        if not self.history:
            empty_item = QListWidgetItem("暂无处理记录")
            empty_item.setTextAlignment(Qt.AlignCenter)
            empty_item.setFlags(Qt.NoItemFlags)
            self.list_widget.addItem(empty_item)
            return

        for i, record in enumerate(self.history):
            item = QListWidgetItem()
            item.setData(Qt.UserRole, i)
            item.setSizeHint(self.create_item_widget(record, i).sizeHint())
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, self.create_item_widget(record, i))

    def create_item_widget(self, record, index):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        time_label = QLabel(f"📅 {record.get('time', '')}")
        time_label.setStyleSheet("color: #86909c; font-size: 12px;")
        time_label.setMinimumWidth(130)
        layout.addWidget(time_label)

        func_label = QLabel(record.get('function', ''))
        func_label.setStyleSheet("""
            background-color: #e8f0ff;
            color: #165dff;
            border-radius: 4px;
            padding: 2px 8px;
            font-size: 12px;
        """)
        func_label.setMinimumWidth(80)
        func_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(func_label)

        input_path = record.get('input_path', '')
        input_name = Path(input_path).name if input_path else ''
        input_label = QLabel(f"📁 {input_name}")
        input_label.setStyleSheet("color: #4e5969; font-size: 12px;")
        input_label.setToolTip(input_path)
        input_label.setMinimumWidth(100)
        input_label.setWordWrap(False)
        layout.addWidget(input_label)

        result_path = record.get('result_path', '')
        result_name = Path(result_path).name if result_path else ''
        result_label = QLabel(f"📂 {result_name}")
        result_label.setStyleSheet("color: #27ae60; font-size: 12px;")
        result_label.setToolTip(result_path)
        result_label.setMinimumWidth(80)
        result_label.setWordWrap(False)
        layout.addWidget(result_label)

        layout.addStretch()

        open_btn = QPushButton("打开")
        open_btn.setFixedSize(55, 28)
        open_btn.setCursor(Qt.PointingHandCursor)
        open_btn.setStyleSheet("""
            QPushButton {
                background-color: #165dff;
                color: white;
                border: none;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #4080ff;
            }
        """)
        open_btn.clicked.connect(lambda: self.open_result(index))
        layout.addWidget(open_btn)

        delete_btn = QPushButton("删除")
        delete_btn.setFixedSize(55, 28)
        delete_btn.setCursor(Qt.PointingHandCursor)
        delete_btn.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #e74c3c;
                border: 1px solid #e74c3c;
                border-radius: 4px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #fff5f5;
            }
        """)
        delete_btn.clicked.connect(lambda: self.delete_record(index))
        layout.addWidget(delete_btn)

        return widget

    def open_result(self, index):
        if 0 <= index < len(self.history):
            result_path = self.history[index].get('result_path', '')
            if result_path and Path(result_path).exists():
                import os
                os.startfile(result_path)
            else:
                QMessageBox.warning(self, "提示", "结果文件夹已被删除或移动")

    def delete_record(self, index):
        if 0 <= index < len(self.history):
            record = self.history[index]
            result_path = record.get('result_path', '')

            reply = QMessageBox.question(
                self, "确认删除",
                "是否同时删除结果文件夹？\n\n是：删除记录和结果文件夹\n否：只删除记录，保留结果",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel
            )

            if reply == QMessageBox.Yes:
                if result_path and Path(result_path).exists():
                    try:
                        shutil.rmtree(result_path)
                    except Exception as e:
                        QMessageBox.warning(self, "提示", f"删除文件夹失败: {str(e)}")
                self.history.pop(index)
                self.save_history()
                self.render_list()

            elif reply == QMessageBox.No:
                self.history.pop(index)
                self.save_history()
                self.render_list()

    def clear_all(self):
        if not self.history:
            return

        reply = QMessageBox.question(
            self, "确认清空",
            "确定要清空全部历史记录吗？\n\n是：清空记录，保留结果文件夹\n否：清空记录，同时删除结果文件夹",
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel
        )

        if reply == QMessageBox.Yes:
            self.history = []
            self.save_history()
            self.render_list()
        elif reply == QMessageBox.No:
            for record in self.history:
                result_path = record.get('result_path', '')
                if result_path and Path(result_path).exists():
                    try:
                        shutil.rmtree(result_path)
                    except Exception:
                        pass
            self.history = []
            self.save_history()
            self.render_list()

    @staticmethod
    def add_record(function_name, input_path, result_path):
        record = {
            'time': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'function': function_name,
            'input_path': input_path,
            'result_path': result_path
        }
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)

        history = []
        if HISTORY_FILE.exists():
            try:
                with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                    history = json.load(f)
            except Exception:
                history = []

        history.insert(0, record)

        if len(history) > 50:
            history = history[:50]

        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
