# -*- coding: utf-8 -*-
"""
确认对话框 - 显示待处理文件列表
"""
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QListWidget, QListWidgetItem
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont


IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp', '.tiff'}
PDF_EXTS = {'.pdf'}


class ConfirmDialog(QDialog):
    def __init__(self, file_list: list, function_name: str, parent=None):
        super().__init__(parent)
        self.file_list = file_list
        self.function_name = function_name
        
        # 统计文件类型
        self.images = [f for f in file_list if f.suffix.lower() in IMAGE_EXTS]
        self.pdfs = [f for f in file_list if f.suffix.lower() in PDF_EXTS]
        self.others = [f for f in file_list if f not in self.images and f not in self.pdfs]
        
        self.setWindowTitle(f"确认{function_name}")
        self.setMinimumSize(500, 450)
        self.setModal(True)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # 标题
        title = QLabel(f"📂 确认{self.function_name}")
        title.setFont(QFont("Microsoft YaHei UI", 16, QFont.Bold))
        title.setStyleSheet("color: #1d2129;")
        layout.addWidget(title)

        # 文件统计信息
        info_frame = QFrame()
        info_frame.setStyleSheet("""
            QFrame {
                background-color: #f7f8fa;
                border-radius: 8px;
                padding: 16px;
            }
        """)
        info_layout = QVBoxLayout(info_frame)
        info_layout.setContentsMargins(12, 12, 12, 12)
        info_layout.setSpacing(10)

        count_label = QLabel(f"📊 共 {len(self.file_list)} 个文件")
        count_label.setStyleSheet("color: #1d2129; font-size: 14px; font-weight: 500;")
        info_layout.addWidget(count_label)

        # 详细统计
        details = []
        if len(self.images) > 0:
            details.append(f"• 图片 {len(self.images)} 张")
        if len(self.pdfs) > 0:
            details.append(f"• PDF {len(self.pdfs)} 个")
        if len(self.others) > 0:
            details.append(f"• 其他 {len(self.others)} 个")
        
        if details:
            detail_label = QLabel("<br>".join(details))
            detail_label.setStyleSheet("color: #4e5969; font-size: 13px; margin-left: 16px;")
            info_layout.addWidget(detail_label)

        layout.addWidget(info_frame)

        # 文件列表（显示前10个）
        if self.file_list:
            list_label = QLabel("📄 待处理文件：")
            list_label.setStyleSheet("color: #1d2129; font-size: 13px; font-weight: 500;")
            layout.addWidget(list_label)

            file_list_widget = QListWidget()
            file_list_widget.setMaximumHeight(150)
            file_list_widget.setStyleSheet("""
                QListWidget {
                    border: 1px solid #e5e6eb;
                    border-radius: 6px;
                    background-color: #ffffff;
                    padding: 4px;
                }
                QListWidget::item {
                    padding: 6px;
                    border-radius: 4px;
                }
                QListWidget::item:hover {
                    background-color: #f2f3f5;
                }
            """)
            
            # 显示前10个文件
            for i, file_path in enumerate(self.file_list[:10]):
                item = QListWidgetItem(f"📄 {file_path.name}")
                item.setToolTip(str(file_path))
                file_list_widget.addItem(item)
            
            # 如果超过10个，显示提示
            if len(self.file_list) > 10:
                more_item = QListWidgetItem(f"... 还有 {len(self.file_list) - 10} 个文件")
                more_item.setForeground(Qt.gray)
                file_list_widget.addItem(more_item)

            layout.addWidget(file_list_widget)

        # 处理说明
        notice_frame = QFrame()
        notice_frame.setStyleSheet("""
            QFrame {
                background-color: #fff7e6;
                border: 1px solid #ffd591;
                border-radius: 8px;
                padding: 12px;
            }
        """)
        notice_layout = QVBoxLayout(notice_frame)
        notice_layout.setContentsMargins(12, 12, 12, 12)
        notice_layout.setSpacing(6)

        notice_title = QLabel("⚠️ 处理说明")
        notice_title.setStyleSheet("color: #d46b08; font-size: 13px; font-weight: 500;")
        notice_layout.addWidget(notice_title)

        notice_text = self.get_notice_text()
        notice_content = QLabel(notice_text)
        notice_content.setStyleSheet("color: #ad6800; font-size: 12px; line-height: 1.6;")
        notice_content.setWordWrap(True)
        notice_layout.addWidget(notice_content)

        layout.addWidget(notice_frame)

        # 按钮区
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("取消")
        cancel_btn.setFixedSize(120, 40)
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #4e5969;
                border: 1px solid #e5e6eb;
                border-radius: 8px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #f2f3f5;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        confirm_text = self.get_confirm_text()
        confirm_btn = QPushButton(confirm_text)
        confirm_btn.setFixedSize(120, 40)
        confirm_btn.setCursor(Qt.PointingHandCursor)
        confirm_btn.setStyleSheet("""
            QPushButton {
                background-color: #165dff;
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #4080ff;
            }
            QPushButton:pressed {
                background-color: #0e42d2;
            }
        """)
        confirm_btn.clicked.connect(self.accept)
        btn_layout.addWidget(confirm_btn)

        layout.addLayout(btn_layout)

    def get_confirm_text(self):
        """获取确认按钮文本"""
        mapping = {
            "证据整理": "开始整理",
            "聊天时间排序": "开始排序",
            "转账计算": "开始计算",
            "起诉状": "生成起诉状",
            "证据准备清单": "生成清单",
            "AI案件分析": "开始分析",
        }
        return mapping.get(self.function_name, "开始处理")

    def get_notice_text(self):
        """获取处理说明文本"""
        base_text = """
            • AI将自动识别文件内容并进行分类整理<br>
            • 处理结果将保存在当前文件夹的「处理结果」子目录中<br>
            • 原始文件保持不变，可放心使用
        """
        
        # 根据功能添加特定说明
        if self.function_name == "聊天时间排序":
            return base_text + "<br>• 将识别聊天截图中的时间信息并按时间排序"
        elif self.function_name == "转账计算":
            return base_text + "<br>• 将识别转账截图并生成Excel统计表"
        elif self.function_name in ("起诉状", "证据准备清单", "AI案件分析"):
            return base_text + "<br>• 将基于案件信息和证据生成相应文档"
        
        return base_text
