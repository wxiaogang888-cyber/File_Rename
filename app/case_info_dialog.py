from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTextEdit, QFrame
)
from PySide6.QtCore import Qt


class CaseInfoDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.case_info_text = ""
        self.init_ui()
        self.setWindowTitle("填写案件信息")
        self.setMinimumWidth(550)
        self.setMinimumHeight(450)
        self.setModal(True)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title_label = QLabel("📝 请填写案件信息")
        title_label.setStyleSheet("font-size: 16px; font-weight: 600; color: #1d2129;")
        layout.addWidget(title_label)

        tip_label = QLabel("填写以下信息将帮助AI更准确地生成法律文书")
        tip_label.setStyleSheet("font-size: 12px; color: #86909c;")
        layout.addWidget(tip_label)

        form_frame = QFrame()
        form_layout = QVBoxLayout(form_frame)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(12)

        plaintiff_row = QHBoxLayout()
        plaintiff_label = QLabel("原告：")
        plaintiff_label.setFixedWidth(70)
        plaintiff_label.setStyleSheet("font-size: 13px; color: #4e5969;")
        self.plaintiff_edit = QLineEdit()
        self.plaintiff_edit.setPlaceholderText("请输入原告姓名/名称")
        self.plaintiff_edit.setStyleSheet("""
            QLineEdit {
                background-color: #f7f8fa;
                border: 1px solid #e5e6eb;
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 13px;
                color: #1d2129;
            }
            QLineEdit:focus {
                border: 2px solid #165dff;
                background-color: #ffffff;
            }
        """)
        plaintiff_row.addWidget(plaintiff_label)
        plaintiff_row.addWidget(self.plaintiff_edit)
        form_layout.addLayout(plaintiff_row)

        defendant_row = QHBoxLayout()
        defendant_label = QLabel("被告：")
        defendant_label.setFixedWidth(70)
        defendant_label.setStyleSheet("font-size: 13px; color: #4e5969;")
        self.defendant_edit = QLineEdit()
        self.defendant_edit.setPlaceholderText("请输入被告姓名/名称")
        self.defendant_edit.setStyleSheet("""
            QLineEdit {
                background-color: #f7f8fa;
                border: 1px solid #e5e6eb;
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 13px;
                color: #1d2129;
            }
            QLineEdit:focus {
                border: 2px solid #165dff;
                background-color: #ffffff;
            }
        """)
        defendant_row.addWidget(defendant_label)
        defendant_row.addWidget(self.defendant_edit)
        form_layout.addLayout(defendant_row)

        cause_row = QHBoxLayout()
        cause_label = QLabel("案由：")
        cause_label.setFixedWidth(70)
        cause_label.setStyleSheet("font-size: 13px; color: #4e5969;")
        self.cause_edit = QLineEdit()
        self.cause_edit.setPlaceholderText("例如：民间借贷纠纷、买卖合同纠纷等")
        self.cause_edit.setStyleSheet("""
            QLineEdit {
                background-color: #f7f8fa;
                border: 1px solid #e5e6eb;
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 13px;
                color: #1d2129;
            }
            QLineEdit:focus {
                border: 2px solid #165dff;
                background-color: #ffffff;
            }
        """)
        cause_row.addWidget(cause_label)
        cause_row.addWidget(self.cause_edit)
        form_layout.addLayout(cause_row)

        desc_label = QLabel("案情描述：")
        desc_label.setStyleSheet("font-size: 13px; color: #4e5969;")
        form_layout.addWidget(desc_label)

        self.desc_edit = QTextEdit()
        self.desc_edit.setPlaceholderText("请简要描述案件事实、诉讼请求、理由等内容...")
        self.desc_edit.setStyleSheet("""
            QTextEdit {
                background-color: #f7f8fa;
                border: 1px solid #e5e6eb;
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 13px;
                color: #1d2129;
                font-family: "Microsoft YaHei UI", sans-serif;
            }
            QTextEdit:focus {
                border: 2px solid #165dff;
                background-color: #ffffff;
            }
        """)
        form_layout.addWidget(self.desc_edit)

        layout.addWidget(form_frame, 1)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setFixedSize(100, 38)
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #4e5969;
                border: 1px solid #e5e6eb;
                border-radius: 8px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #f2f3f5;
            }
        """)
        self.cancel_btn.clicked.connect(self.reject)

        self.confirm_btn = QPushButton("确认处理")
        self.confirm_btn.setFixedSize(100, 38)
        self.confirm_btn.setCursor(Qt.PointingHandCursor)
        self.confirm_btn.setStyleSheet("""
            QPushButton {
                background-color: #165dff;
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #4080ff;
            }
            QPushButton:pressed {
                background-color: #0e42d2;
            }
        """)
        self.confirm_btn.clicked.connect(self.on_confirm)

        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addSpacing(10)
        btn_layout.addWidget(self.confirm_btn)
        layout.addLayout(btn_layout)

    def on_confirm(self):
        plaintiff = self.plaintiff_edit.text().strip()
        defendant = self.defendant_edit.text().strip()
        cause = self.cause_edit.text().strip()
        desc = self.desc_edit.toPlainText().strip()

        parts = []
        if plaintiff:
            parts.append(f"原告：{plaintiff}")
        if defendant:
            parts.append(f"被告：{defendant}")
        if cause:
            parts.append(f"案由：{cause}")
        if desc:
            parts.append(f"\n案情描述：\n{desc}")

        self.case_info_text = "\n".join(parts)
        self.accept()

    def get_case_info(self):
        return self.case_info_text
