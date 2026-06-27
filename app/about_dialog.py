from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPixmap


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("定制开发 & 支持")
        self.setMinimumWidth(420)
        self.setModal(True)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(20)

        title = QLabel("🐱 归档猫")
        title.setFont(QFont("Microsoft YaHei UI", 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #1d2129;")
        layout.addWidget(title)

        subtitle = QLabel("律师证据智能处理工具")
        subtitle.setFont(QFont("Microsoft YaHei UI", 12))
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #86909c;")
        layout.addWidget(subtitle)

        version = QLabel("版本 v1.0")
        version.setFont(QFont("Microsoft YaHei UI", 11))
        version.setAlignment(Qt.AlignCenter)
        version.setStyleSheet("color: #4e5969;")
        layout.addWidget(version)

        line = QLabel()
        line.setStyleSheet("background-color: #e5e6eb; max-height: 1px; min-height: 1px;")
        layout.addWidget(line)

        contact_title = QLabel("📧 联系作者")
        contact_title.setFont(QFont("Microsoft YaHei UI", 13, QFont.Bold))
        contact_title.setStyleSheet("color: #1d2129;")
        layout.addWidget(contact_title)

        contact_content = QLabel("如有问题或建议，欢迎反馈\n微信：wangmutou77\n邮箱：zcdwmt@163.com")
        contact_content.setFont(QFont("Microsoft YaHei UI", 12))
        contact_content.setStyleSheet("color: #4e5969; line-height: 1.8;")
        contact_content.setAlignment(Qt.AlignCenter)
        layout.addWidget(contact_content)

        donates = [
            ("💖 对您有用，感谢打赏，为作者续命", "请扫描下方二维码"),
        ]

        for title_text, desc_text in donates:
            donate_title = QLabel(title_text)
            donate_title.setFont(QFont("Microsoft YaHei UI", 13, QFont.Bold))
            donate_title.setStyleSheet("color: #1d2129; margin-top: 8px;")
            layout.addWidget(donate_title)

            donate_content = QLabel(desc_text)
            donate_content.setFont(QFont("Microsoft YaHei UI", 12))
            donate_content.setStyleSheet("color: #4e5969; line-height: 1.8;")
            donate_content.setAlignment(Qt.AlignCenter)
            layout.addWidget(donate_content)

            resources_dir = Path(__file__).resolve().parent / 'resources'
            qr_path = resources_dir / 'wechat_qr.png'

            qr_label = QLabel()
            qr_label.setFixedSize(160, 160)
            qr_label.setAlignment(Qt.AlignCenter)

            if qr_path.exists():
                pixmap = QPixmap(str(qr_path))
                pixmap = pixmap.scaled(150, 150, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                qr_label.setPixmap(pixmap)
                qr_label.setStyleSheet("""
                    QLabel {
                        border-radius: 8px;
                    }
                """)
            else:
                qr_label.setText("📱 请将微信收款码\n保存为 wechat_qr.png\n放入 resources 文件夹")
                qr_label.setStyleSheet("""
                    QLabel {
                        background-color: #f7f8fa;
                        border: 2px dashed #d9dee3;
                        border-radius: 8px;
                        color: #86909c;
                        font-size: 12px;
                    }
                """)

            qr_h_layout = QHBoxLayout()
            qr_h_layout.addStretch()
            qr_h_layout.addWidget(qr_label)
            qr_h_layout.addStretch()
            layout.addLayout(qr_h_layout)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.setFixedSize(120, 40)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("""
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
        """)
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)
