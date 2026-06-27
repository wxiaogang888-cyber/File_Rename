# -*- coding: utf-8 -*-
"""
文件导入对话框
支持导入文件夹和单个文件到 data/files/ 目录
"""
import shutil
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QProgressBar, QFrame, QMessageBox, QRadioButton, QButtonGroup
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont


class ImportWorker(QThread):
    """导入工作线程"""
    progress = Signal(int, int)  # (current, total)
    log = Signal(str)
    finished = Signal(bool, str)
    conflict = Signal(str, str)  # (source_name, target_path) - 发现重名时询问

    def __init__(self, source_paths: list, target_dir: Path, conflict_strategy: str = "rename"):
        """
        conflict_strategy: "rename"=自动重命名, "skip"=跳过, "overwrite"=覆盖
        """
        super().__init__()
        self.source_paths = source_paths
        self.target_dir = target_dir
        self.conflict_strategy = conflict_strategy

    def run(self):
        try:
            total = len(self.source_paths)
            copied = 0
            skipped = 0

            for i, source in enumerate(self.source_paths):
                source = Path(source)

                if source.is_file():
                    target = self.target_dir / source.name
                    if target.exists():
                        if self.conflict_strategy == "skip":
                            skipped += 1
                            self.log.emit(f"⏭️ 跳过（已存在）：{source.name}")
                            self.progress.emit(i + 1, total)
                            continue
                        elif self.conflict_strategy == "rename":
                            counter = 1
                            while target.exists():
                                stem = source.stem
                                suffix = source.suffix
                                target = self.target_dir / f"{stem}_{counter}{suffix}"
                                counter += 1

                    shutil.copy2(source, target)
                    copied += 1
                    self.log.emit(f"✅ 已复制：{source.name}")

                elif source.is_dir():
                    target = self.target_dir / source.name
                    if target.exists():
                        if self.conflict_strategy == "skip":
                            skipped += 1
                            self.log.emit(f"️ 跳过文件夹（已存在）：{source.name}")
                            self.progress.emit(i + 1, total)
                            continue
                        elif self.conflict_strategy == "rename":
                            counter = 1
                            while target.exists():
                                target = self.target_dir / f"{source.name}_{counter}"
                                counter += 1

                    shutil.copytree(source, target)
                    copied += 1
                    self.log.emit(f"✅ 已复制文件夹：{source.name}")

                self.progress.emit(i + 1, total)

            msg = f"成功导入 {copied} 个项目"
            if skipped > 0:
                msg += f"，跳过 {skipped} 个"
            self.finished.emit(True, msg)

        except Exception as e:
            self.finished.emit(False, f"导入失败：{str(e)}")


class ImportDialog(QDialog):
    """文件导入对话框"""
    
    def __init__(self, target_dir: Path, parent=None):
        super().__init__(parent)
        self.target_dir = target_dir
        self.source_paths = []
        self.worker = None
        
        self.setWindowTitle("导入文件")
        self.setMinimumSize(500, 400)
        self.setModal(True)
        
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # 标题
        title = QLabel("📁 导入文件到文件管理器")
        title.setFont(QFont("Microsoft YaHei UI", 16, QFont.Bold))
        title.setStyleSheet("color: #1d2129;")
        layout.addWidget(title)
        
        # 目标路径显示
        target_frame = QFrame()
        target_frame.setStyleSheet("""
            QFrame {
                background-color: #f7f8fa;
                border-radius: 8px;
                padding: 12px;
            }
        """)
        target_layout = QHBoxLayout(target_frame)
        target_layout.setContentsMargins(12, 8, 12, 8)
        
        target_label = QLabel(f"📂 目标位置：{self.target_dir.name}")
        target_label.setStyleSheet("color: #4e5969; font-size: 13px;")
        target_layout.addWidget(target_label)
        target_layout.addStretch()
        
        layout.addWidget(target_frame)
        
        # 导入按钮区
        btn_frame = QFrame()
        btn_layout = QVBoxLayout(btn_frame)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.setSpacing(12)
        
        # 导入文件夹按钮
        self.import_folder_btn = QPushButton("📁 导入文件夹")
        self.import_folder_btn.setObjectName("importBtn")
        self.import_folder_btn.setCursor(Qt.PointingHandCursor)
        self.import_folder_btn.setMinimumHeight(50)
        self.import_folder_btn.clicked.connect(self.select_folder)
        layout.addWidget(self.import_folder_btn)
        
        # 导入文件按钮
        self.import_file_btn = QPushButton("📄 导入文件")
        self.import_file_btn.setObjectName("importBtn")
        self.import_file_btn.setCursor(Qt.PointingHandCursor)
        self.import_file_btn.setMinimumHeight(50)
        self.import_file_btn.clicked.connect(self.select_files)
        layout.addWidget(self.import_file_btn)
        
        layout.addWidget(btn_frame)
        
        # 重名处理策略
        strategy_frame = QFrame()
        strategy_frame.setStyleSheet("""
            QFrame {
                background-color: #f7f8fa;
                border-radius: 8px;
                padding: 12px;
            }
        """)
        strategy_layout = QVBoxLayout(strategy_frame)
        strategy_layout.setContentsMargins(12, 8, 12, 8)
        
        strategy_title = QLabel("遇到重名文件时：")
        strategy_title.setStyleSheet("color: #1d2129; font-size: 13px; font-weight: 500;")
        strategy_layout.addWidget(strategy_title)
        
        self.strategy_group = QButtonGroup(self)
        
        self.rename_radio = QRadioButton("自动重命名（推荐）")
        self.rename_radio.setChecked(True)
        self.rename_radio.setStyleSheet("color: #4e5969; font-size: 12px;")
        strategy_layout.addWidget(self.rename_radio)
        self.strategy_group.addButton(self.rename_radio, 0)
        
        self.skip_radio = QRadioButton("跳过已存在的文件")
        self.skip_radio.setStyleSheet("color: #4e5969; font-size: 12px;")
        strategy_layout.addWidget(self.skip_radio)
        self.strategy_group.addButton(self.skip_radio, 1)
        
        layout.addWidget(strategy_frame)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # 日志区
        self.log_label = QLabel("")
        self.log_label.setStyleSheet("color: #4e5969; font-size: 12px;")
        self.log_label.setWordWrap(True)
        layout.addWidget(self.log_label, 1)
        
        # 底部按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self.close_btn = QPushButton("关闭")
        self.close_btn.setFixedSize(100, 36)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setStyleSheet("""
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
        self.close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.close_btn)
        
        layout.addLayout(btn_layout)
    
    def select_folder(self):
        """选择文件夹导入"""
        folder = QFileDialog.getExistingDirectory(
            self, "选择要导入的文件夹", str(Path.home())
        )
        if folder:
            self.source_paths = [folder]
            self.start_import()
    
    def select_files(self):
        """选择文件导入"""
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择要导入的文件", str(Path.home()),
            "所有文件 (*.*);;图片文件 (*.jpg *.jpeg *.png *.bmp);;PDF文件 (*.pdf)"
        )
        if files:
            self.source_paths = files
            self.start_import()
    
    def start_import(self):
        """开始导入"""
        if not self.source_paths:
            return
        
        # 获取重名处理策略
        strategy_id = self.strategy_group.checkedId()
        strategy_map = {0: "rename", 1: "skip"}
        strategy = strategy_map.get(strategy_id, "rename")
        
        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(len(self.source_paths))
        self.progress_bar.setValue(0)
        
        self.import_folder_btn.setEnabled(False)
        self.import_file_btn.setEnabled(False)
        
        self.worker = ImportWorker(self.source_paths, self.target_dir, conflict_strategy=strategy)
        self.worker.progress.connect(self.update_progress)
        self.worker.log.connect(self.update_log)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()
    
    def update_progress(self, current, total):
        """更新进度"""
        self.progress_bar.setValue(current)
    
    def update_log(self, message):
        """更新日志"""
        self.log_label.setText(message)
    
    def on_finished(self, success, message):
        """导入完成"""
        self.progress_bar.setVisible(False)
        self.import_folder_btn.setEnabled(True)
        self.import_file_btn.setEnabled(True)
        
        if success:
            QMessageBox.information(self, "成功", message)
        else:
            QMessageBox.warning(self, "失败", message)
