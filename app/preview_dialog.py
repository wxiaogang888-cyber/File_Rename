# -*- coding: utf-8 -*-
"""
文件预览对话框
支持图片和PDF的内置预览
"""
import os
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QFrame,
    QWidget, QSizePolicy
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QImage, QPainter, QColor


class PreviewDialog(QDialog):
    """文件预览对话框"""
    
    def __init__(self, file_path: Path, sibling_files: list, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.sibling_files = sibling_files
        self.current_index = sibling_files.index(file_path) if file_path in sibling_files else 0
        
        self.setWindowTitle(f"预览 - {file_path.name}")
        self.setMinimumSize(800, 600)
        self.resize(1000, 750)
        self.setModal(True)
        
        self.zoom_level = 1.0
        self.pdf_doc = None  # PDF文档对象
        self.pdf_page_count = 0
        self.pdf_current_page = 0
        self.init_ui()
        self.show_current_file()
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 顶部工具栏
        toolbar = QFrame()
        toolbar.setObjectName("previewToolbar")
        toolbar.setFixedHeight(50)
        
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(16, 8, 16, 8)
        
        # 文件名
        self.file_name_label = QLabel()
        self.file_name_label.setStyleSheet("color: #1d2129; font-size: 14px; font-weight: 500;")
        toolbar_layout.addWidget(self.file_name_label)
        
        toolbar_layout.addStretch()
        
        # 缩放控制
        self.zoom_out_btn = QPushButton("−")
        self.zoom_out_btn.setFixedSize(32, 32)
        self.zoom_out_btn.setCursor(Qt.PointingHandCursor)
        self.zoom_out_btn.clicked.connect(self.zoom_out)
        toolbar_layout.addWidget(self.zoom_out_btn)
        
        self.zoom_label = QLabel("100%")
        self.zoom_label.setFixedWidth(60)
        self.zoom_label.setAlignment(Qt.AlignCenter)
        self.zoom_label.setStyleSheet("color: #4e5969; font-size: 13px;")
        toolbar_layout.addWidget(self.zoom_label)
        
        self.zoom_in_btn = QPushButton("+")
        self.zoom_in_btn.setFixedSize(32, 32)
        self.zoom_in_btn.setCursor(Qt.PointingHandCursor)
        self.zoom_in_btn.clicked.connect(self.zoom_in)
        toolbar_layout.addWidget(self.zoom_in_btn)
        
        self.fit_btn = QPushButton("适应窗口")
        self.fit_btn.setCursor(Qt.PointingHandCursor)
        self.fit_btn.clicked.connect(self.fit_to_window)
        toolbar_layout.addWidget(self.fit_btn)
        
        toolbar_layout.addSpacing(16)
        
        # 导航按钮
        self.prev_btn = QPushButton("◀ 上一张")
        self.prev_btn.setCursor(Qt.PointingHandCursor)
        self.prev_btn.clicked.connect(self.show_prev)
        toolbar_layout.addWidget(self.prev_btn)
        
        self.page_label = QLabel()
        self.page_label.setStyleSheet("color: #4e5969; font-size: 13px;")
        toolbar_layout.addWidget(self.page_label)
        
        self.next_btn = QPushButton("下一张 ▶")
        self.next_btn.setCursor(Qt.PointingHandCursor)
        self.next_btn.clicked.connect(self.show_next)
        toolbar_layout.addWidget(self.next_btn)
        
        # PDF翻页按钮（初始隐藏）
        self.pdf_prev_btn = QPushButton("◀ 上一页")
        self.pdf_prev_btn.setCursor(Qt.PointingHandCursor)
        self.pdf_prev_btn.clicked.connect(self.pdf_prev_page)
        self.pdf_prev_btn.setVisible(False)
        toolbar_layout.addWidget(self.pdf_prev_btn)
        
        self.pdf_page_label = QLabel()
        self.pdf_page_label.setStyleSheet("color: #4e5969; font-size: 13px;")
        self.pdf_page_label.setVisible(False)
        toolbar_layout.addWidget(self.pdf_page_label)
        
        self.pdf_next_btn = QPushButton("下一页 ▶")
        self.pdf_next_btn.setCursor(Qt.PointingHandCursor)
        self.pdf_next_btn.clicked.connect(self.pdf_next_page)
        self.pdf_next_btn.setVisible(False)
        toolbar_layout.addWidget(self.pdf_next_btn)
        
        toolbar_layout.addSpacing(16)
        
        # 关闭按钮
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(32, 32)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.clicked.connect(self.close)
        toolbar_layout.addWidget(close_btn)
        
        layout.addWidget(toolbar)
        
        # 预览区域
        self.graphics_view = QGraphicsView()
        self.graphics_view.setObjectName("previewArea")
        self.graphics_scene = QGraphicsScene(self)
        self.graphics_view.setScene(self.graphics_scene)
        self.graphics_view.setRenderHint(QPainter.SmoothPixmapTransform)
        self.graphics_view.setDragMode(QGraphicsView.ScrollHandDrag)
        self.graphics_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        
        layout.addWidget(self.graphics_view, 1)
        
        # 底部状态栏
        status_bar = QFrame()
        status_bar.setObjectName("previewStatusBar")
        status_bar.setFixedHeight(32)
        
        status_layout = QHBoxLayout(status_bar)
        status_layout.setContentsMargins(16, 4, 16, 4)
        
        self.file_info_label = QLabel()
        self.file_info_label.setStyleSheet("color: #86909c; font-size: 12px;")
        status_layout.addWidget(self.file_info_label)
        
        status_layout.addStretch()
        
        layout.addWidget(status_bar)
    
    def show_current_file(self):
        """显示当前文件"""
        if not self.sibling_files:
            return
        
        self.file_path = self.sibling_files[self.current_index]
        self.file_name_label.setText(self.file_path.name)
        
        # 更新导航按钮状态
        self.prev_btn.setEnabled(self.current_index > 0)
        self.next_btn.setEnabled(self.current_index < len(self.sibling_files) - 1)
        self.page_label.setText(f"{self.current_index + 1} / {len(self.sibling_files)}")
        
        # 关闭PDF文档
        if self.pdf_doc:
            try:
                self.pdf_doc.close()
            except:
                pass
            self.pdf_doc = None
        self.pdf_current_page = 0
        self.pdf_page_count = 0
        
        # 显示文件
        ext = self.file_path.suffix.lower()
        
        if ext in {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp', '.tiff'}:
            self.show_image()
        elif ext == '.pdf':
            self.show_pdf()
        
        # 更新文件信息
        file_size = self.file_path.stat().st_size
        size_str = self.format_size(file_size)
        self.file_info_label.setText(f"{self.file_path.name} | {size_str}")
    
    def show_image(self):
        """显示图片"""
        pixmap = QPixmap(str(self.file_path))
        if pixmap.isNull():
            return
        
        self.graphics_scene.clear()
        self.pixmap_item = QGraphicsPixmapItem(pixmap)
        self.graphics_scene.addItem(self.pixmap_item)
        
        # 适应窗口
        self.fit_to_window()
    
    def show_pdf(self):
        """显示PDF（支持多页翻页）"""
        try:
            import fitz  # PyMuPDF
            
            self.pdf_doc = fitz.open(str(self.file_path))
            self.pdf_page_count = self.pdf_doc.page_count
            self.pdf_current_page = 0
            
            if self.pdf_page_count == 0:
                return
            
            # 显示/隐藏PDF翻页按钮
            is_multi_page = self.pdf_page_count > 1
            self.pdf_prev_btn.setVisible(is_multi_page)
            self.pdf_page_label.setVisible(is_multi_page)
            self.pdf_next_btn.setVisible(is_multi_page)
            
            self._render_pdf_page(0)
        
        except ImportError:
            self.show_error("需要安装 PyMuPDF 库来预览PDF文件")
        except Exception as e:
            self.show_error(f"PDF预览失败：{str(e)}")
    
    def _render_pdf_page(self, page_num):
        """渲染PDF指定页"""
        if not self.pdf_doc or page_num < 0 or page_num >= self.pdf_page_count:
            return
        
        self.pdf_current_page = page_num
        
        page = self.pdf_doc[page_num]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x缩放提高清晰度
        
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(img)
        
        self.graphics_scene.clear()
        self.pixmap_item = QGraphicsPixmapItem(pixmap)
        self.graphics_scene.addItem(self.pixmap_item)
        
        self.fit_to_window()
        
        if self.pdf_page_count > 1:
            self.pdf_page_label.setText(f"第 {page_num + 1} / {self.pdf_page_count} 页")
            self.pdf_prev_btn.setEnabled(page_num > 0)
            self.pdf_next_btn.setEnabled(page_num < self.pdf_page_count - 1)
    
    def pdf_prev_page(self):
        """PDF上一页"""
        if self.pdf_current_page > 0:
            self._render_pdf_page(self.pdf_current_page - 1)
    
    def pdf_next_page(self):
        """PDF下一页"""
        if self.pdf_current_page < self.pdf_page_count - 1:
            self._render_pdf_page(self.pdf_current_page + 1)
    
    def show_error(self, message):
        """显示错误信息"""
        self.graphics_scene.clear()
        error_label = QLabel(message)
        error_label.setStyleSheet("color: #e74c3c; font-size: 14px; padding: 20px;")
        error_label.setAlignment(Qt.AlignCenter)
        self.graphics_scene.addWidget(error_label)
    
    def show_prev(self):
        """显示上一张"""
        if self.current_index > 0:
            self.current_index -= 1
            self.show_current_file()
    
    def show_next(self):
        """显示下一张"""
        if self.current_index < len(self.sibling_files) - 1:
            self.current_index += 1
            self.show_current_file()
    
    def zoom_in(self):
        """放大"""
        self.zoom_level *= 1.2
        self.apply_zoom()
    
    def zoom_out(self):
        """缩小"""
        self.zoom_level /= 1.2
        self.apply_zoom()
    
    def fit_to_window(self):
        """适应窗口"""
        if hasattr(self, 'pixmap_item'):
            view_size = self.graphics_view.viewport().size()
            pixmap_size = self.pixmap_item.pixmap().size()
            
            scale_w = view_size.width() / pixmap_size.width()
            scale_h = view_size.height() / pixmap_size.height()
            self.zoom_level = min(scale_w, scale_h) * 0.95
            
            self.apply_zoom()
    
    def apply_zoom(self):
        """应用缩放"""
        if hasattr(self, 'pixmap_item'):
            self.pixmap_item.setScale(self.zoom_level)
            self.zoom_label.setText(f"{int(self.zoom_level * 100)}%")
    
    def format_size(self, size: int) -> str:
        """格式化文件大小"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"
    
    def keyPressEvent(self, event):
        """键盘事件"""
        ext = self.file_path.suffix.lower() if self.file_path else ''
        if ext == '.pdf' and self.pdf_page_count > 1:
            # PDF模式下左右键翻页
            if event.key() == Qt.Key_Left:
                self.pdf_prev_page()
                return
            elif event.key() == Qt.Key_Right:
                self.pdf_next_page()
                return
        if event.key() == Qt.Key_Left:
            self.show_prev()
        elif event.key() == Qt.Key_Right:
            self.show_next()
        elif event.key() == Qt.Key_Plus or event.key() == Qt.Key_Equal:
            self.zoom_in()
        elif event.key() == Qt.Key_Minus:
            self.zoom_out()
        elif event.key() == Qt.Key_F:
            self.fit_to_window()
        elif event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)
