# -*- coding: utf-8 -*-
"""
文件管理器组件 - 百度网盘风格
- 列表模式：QTableView（带列标题、文件名截断+Tooltip、彩色类型图标）
- 网格模式：QScrollArea + 流式布局 + FileItemWidget（完全掌控渲染）
- 顶部Tab分类导航 + 搜索筛选
"""
import os
import shutil
import struct
from pathlib import Path
from datetime import datetime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableView, QStackedWidget, QFrame, QMenu,
    QFileDialog, QMessageBox, QInputDialog, QAbstractItemView,
    QHeaderView, QToolButton, QSizePolicy, QLineEdit,
    QFileSystemModel, QStyledItemDelegate, QStyle, QStyleOptionViewItem,
    QComboBox, QScrollArea, QLayout, QLayoutItem, QListView
)
from PySide6.QtCore import (
    Qt, QDir, QModelIndex, Signal, QSortFilterProxyModel, QRect, QSize, QEvent, QPoint, QTimer,
    QThread
)
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtGui import (
    QAction, QDesktopServices, QCursor, QIcon, QPixmap, QPainter,
    QPalette, QFont, QColor, QPen, QBrush
)
from PySide6.QtWidgets import QToolTip


# 文件存储根目录
FILES_ROOT = Path(__file__).resolve().parent.parent / "data" / "files"

# 文件类型分类（扩展名）
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp', '.tiff', '.svg', '.ico', '.raw', '.cr2', '.nef'}
PDF_EXTS = {'.pdf'}
DOC_EXTS = {'.doc', '.docx', '.txt', '.xlsx', '.xls', '.ppt', '.pptx', '.csv', '.rtf', '.odt', '.ods', '.odp', '.wps', '.et', '.dps'}
VIDEO_EXTS = {'.mp4', '.avi', '.mov', '.wmv', '.mkv', '.flv', '.rmvb', '.rm', '.3gp', '.webm', '.m4v', '.mpg', '.mpeg'}
AUDIO_EXTS = {'.mp3', '.wav', '.flac', '.aac', '.ogg', '.wma', '.m4a', '.ape', '.alac', '.mid', '.midi'}
ARCHIVE_EXTS = {'.zip', '.rar', '.7z', '.tar', '.gz', '.bz2', '.xz', '.cab', '.iso', '.dmg'}
CODE_EXTS = {'.py', '.js', '.java', '.c', '.cpp', '.h', '.cs', '.go', '.rs', '.rb', '.php', '.html', '.css', '.xml', '.json', '.yaml', '.yml', '.md', '.sql', '.sh', '.bat'}

# 文件类型颜色映射（参考百度网盘风格）
FILE_TYPE_COLORS = {
    'folder': QColor(255, 193, 7),
    'image': QColor(76, 175, 80),
    'pdf': QColor(244, 67, 54),
    'doc': QColor(33, 150, 243),
    'video': QColor(156, 39, 176),
    'audio': QColor(255, 152, 0),
    'archive': QColor(121, 134, 203),
    'code': QColor(96, 125, 139),
    'other': QColor(158, 158, 158),
}

FILE_TYPE_LABELS = {
    'folder': '文件夹', 'image': '图片', 'pdf': 'PDF',
    'doc': '文档', 'video': '视频', 'audio': '音频',
    'archive': '压缩包', 'code': '代码', 'other': '其他',
}

# 文件头魔数签名（RIFF统一处理，通过第8-11字节区分WEBP/WAVE）
MAGIC_SIGNATURES = [
    (0, b'\x89PNG\r\n\x1a\n', 'image'),
    (0, b'\xff\xd8\xff', 'image'),
    (0, b'GIF87a', 'image'),
    (0, b'GIF89a', 'image'),
    (0, b'BM', 'image'),
    (0, b'II*\x00', 'image'),
    (0, b'MM\x00*', 'image'),
    (0, b'%PDF', 'pdf'),
    (0, b'PK\x03\x04', 'archive'),
    (0, b'Rar!\x1a\x07', 'archive'),
    (0, b'7z\xbc\xaf\x27\x1c', 'archive'),
    (0, b'\x1f\x8b', 'archive'),
    (0, b'\xfd7zXZ\x00', 'archive'),
    (0, b'\x00\x00\x01\x00', 'other'),
    (0, b'ID3', 'audio'),
    (0, b'\xff\xfb', 'audio'),
    (0, b'OggS', 'audio'),
    (0, b'fLaC', 'audio'),
    (0, b'\x00\x00\x00\x18ftyp', 'video'),
    (0, b'\x00\x00\x00\x1cftyp', 'video'),
    (0, b'\x00\x00\x00 ftyp', 'video'),
    (0, b'\x1aE\xdf\xa3', 'video'),
    (0, b'ftyp', 'video'),
]


def _detect_type_by_magic(path: Path) -> str:
    """基于文件头魔数检测文件类型"""
    try:
        with open(path, 'rb') as f:
            header = f.read(32)
        if len(header) < 4:
            return 'other'
        # 特殊处理RIFF容器（WEBP图片 / WAV音频）
        if header[:4] == b'RIFF' and len(header) >= 12:
            riff_type = header[8:12]
            if riff_type == b'WEBP':
                return 'image'
            elif riff_type == b'WAVE':
                return 'audio'
            return 'other'
        for offset, signature, ftype in MAGIC_SIGNATURES:
            if header[offset:offset + len(signature)] == signature:
                return ftype
    except (OSError, IOError):
        pass
    return 'other'


def get_file_type(path: Path) -> str:
    """获取文件类型分类（扩展名 + 魔数双重检测）"""
    if path.is_dir():
        return 'folder'
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        return 'image'
    if ext in PDF_EXTS:
        return 'pdf'
    if ext in DOC_EXTS:
        return 'doc'
    if ext in VIDEO_EXTS:
        return 'video'
    if ext in AUDIO_EXTS:
        return 'audio'
    if ext in ARCHIVE_EXTS:
        return 'archive'
    if ext in CODE_EXTS:
        return 'code'
    return _detect_type_by_magic(path)


def get_file_type_color(path: Path) -> QColor:
    return FILE_TYPE_COLORS.get(get_file_type(path), FILE_TYPE_COLORS['other'])


def get_file_type_label(path: Path) -> str:
    return FILE_TYPE_LABELS.get(get_file_type(path), FILE_TYPE_LABELS['other'])


def draw_type_icon(painter: QPainter, rect: QRect, path: Path):
    """绘制彩色文件类型图标"""
    ftype = get_file_type(path)
    color = FILE_TYPE_COLORS.get(ftype, FILE_TYPE_COLORS['other'])

    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setBrush(QBrush(color))
    painter.setPen(QPen(Qt.NoPen))

    margin = max(2, rect.width() // 8)
    icon_rect = QRect(
        rect.x() + margin, rect.y() + margin,
        rect.width() - margin * 2, rect.height() - margin * 2
    )

    if ftype == 'folder':
        folder_width = icon_rect.width()
        folder_height = icon_rect.height()
        label_height = folder_height // 3

        painter.drawRoundedRect(icon_rect, 4, 4)

        label_rect = QRect(icon_rect.x(), icon_rect.y(), folder_width * 0.6, label_height)
        painter.drawRect(label_rect)

        inner_margin = max(2, folder_width // 12)
        inner_rect = QRect(
            icon_rect.x() + inner_margin,
            icon_rect.y() + label_height + inner_margin,
            folder_width - inner_margin * 2,
            folder_height - label_height - inner_margin * 2
        )
        lighter_color = QColor(
            min(255, color.red() + 30),
            min(255, color.green() + 30),
            min(255, color.blue() + 30)
        )
        painter.setBrush(QBrush(lighter_color))
        painter.drawRoundedRect(inner_rect, 2, 2)
    else:
        painter.drawRoundedRect(icon_rect, 4, 4)

        letter_map = {
            'image': 'I', 'pdf': 'P',
            'doc': 'D', 'video': 'V', 'audio': 'A',
            'archive': 'Z', 'code': 'C', 'other': '?'
        }
        letter = letter_map.get(ftype, '?')

        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(max(10, icon_rect.height() - 4))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QPen(QColor(255, 255, 255)))
        painter.drawText(icon_rect, Qt.AlignCenter, letter)





def make_type_icon(path: Path, size: int = 56) -> QPixmap:
    """快速生成文件类型图标（不加载真实图片，避免卡顿）"""
    result = QPixmap(size, size)
    result.fill(QColor(245, 245, 245))
    p = QPainter(result)
    icon_rect = QRect(8, 8, size - 16, size - 16)
    draw_type_icon(p, icon_rect, path)
    p.end()
    return result


class ThumbnailLoader(QThread):
    """异步缩略图加载器：分批加载图片，避免主线程卡顿"""
    thumbnail_ready = Signal(str, QPixmap)
    batch_loaded = Signal()
    finished = Signal()

    def __init__(self, paths: list, size: int = 56, batch_size: int = 4):
        super().__init__()
        self._paths = paths
        self._size = size
        self._batch_size = batch_size
        self._running = True

    def stop(self):
        self._running = False

    def run(self):
        total = len(self._paths)
        for i in range(0, total, self._batch_size):
            if not self._running:
                break
            batch = self._paths[i:i + self._batch_size]
            for path in batch:
                if not self._running:
                    break
                if not path.exists():
                    continue
                try:
                    pixmap = QPixmap(str(path))
                    if not pixmap.isNull():
                        scaled = pixmap.scaled(self._size, self._size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                        result = QPixmap(self._size, self._size)
                        result.fill(QColor(245, 245, 245))
                        p = QPainter(result)
                        x = (self._size - scaled.width()) // 2
                        y = (self._size - scaled.height()) // 2
                        p.drawPixmap(x, y, scaled)
                        p.end()
                        self.thumbnail_ready.emit(str(path), result)
                except Exception:
                    pass
            self.batch_loaded.emit()
            QThread.msleep(80)
        self.finished.emit()


class GridItemDelegate(QStyledItemDelegate):
    """网格视图自定义委托：支持渐进式加载缩略图"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._model = None
        self._thumbnail_cache = {}
        self._loading_paths = set()
        self._view = None
        self._loader = None
        self.target_icon_size = 64

    def set_file_model(self, model: QFileSystemModel):
        self._model = model

    def set_view(self, view):
        self._view = view

    def start_loading(self, paths: list):
        """开始异步加载缩略图"""
        image_paths = [p for p in paths if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
        if not image_paths:
            return

        if self._loader and self._loader.isRunning():
            self._loader.stop()
            self._loader.wait()

        self._loading_paths = set(str(p) for p in image_paths)
        self._loader = ThumbnailLoader(image_paths, self.target_icon_size, batch_size=4)
        self._loader.thumbnail_ready.connect(self._on_thumbnail_ready)
        self._loader.batch_loaded.connect(self._on_batch_loaded)
        self._loader.finished.connect(self._on_loading_finished)
        self._loader.start()

    def _on_thumbnail_ready(self, path_str: str, pixmap: QPixmap):
        """收到一张缩略图，更新缓存并触发重绘"""
        self._thumbnail_cache[path_str] = pixmap
        if path_str in self._loading_paths:
            self._loading_paths.remove(path_str)
        if self._view:
            self._view.viewport().update()

    def _on_batch_loaded(self):
        """一批缩略图加载完成，触发视图更新"""
        if self._view:
            self._view.viewport().update()

    def _on_loading_finished(self):
        """加载完成"""
        self._loading_paths.clear()
        if self._view:
            self._view.viewport().update()

    def clear_cache(self):
        self._thumbnail_cache.clear()
        self._loading_paths.clear()
        if self._loader and self._loader.isRunning():
            self._loader.stop()
            self._loader.wait()

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        painter.save()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        
        # ==========================================
        # 1. 绘制背景
        # ==========================================
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, option.palette.highlight())
        else:
            painter.fillRect(option.rect, QColor(255, 255, 255))

        # ==========================================
        # 2. 获取图标（统一使用自定义图标，不使用系统图标）
        # ==========================================
        base_icon_size = getattr(self, 'target_icon_size', 64)
        target_size = QSize(base_icon_size, base_icon_size)
        
        pixmap = None
        is_folder = False
        
        if self._model:
            proxy_model = index.model()
            if hasattr(proxy_model, 'mapToSource'):
                source_index = proxy_model.mapToSource(index)
                path = Path(self._model.filePath(source_index))
            else:
                path = Path(self._model.filePath(index))
            
            is_folder = path.is_dir()
            thumb = self._get_thumbnail(path, base_icon_size)
            if thumb:
                pixmap = thumb

        # 【防翻车核心】：不管原图多大，强行等比缩放到 target_size 内！
        if pixmap and not pixmap.isNull():
            scaled_pixmap = pixmap.scaled(target_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        else:
            scaled_pixmap = QPixmap(target_size)
            scaled_pixmap.fill(Qt.transparent)

        # ==========================================
        # 3. 使用完美公式进行排版计算
        # ==========================================
        icon_w = scaled_pixmap.width()
        icon_h = scaled_pixmap.height()
        
        gap = 8           # 图标和文字之间的空隙
        text_height = 25  # 给文字预留的高度

        total_content_height = icon_h + gap + text_height

        # 整体垂直居中于格子
        start_y = max(option.rect.y(), option.rect.y() + (option.rect.height() - total_content_height) // 2)

        # 图标绘制位置 (水平居中)
        draw_x = option.rect.x() + (option.rect.width() - icon_w) // 2
        draw_y = start_y

        # 文字绘制区域
        text_rect = QRect(
            option.rect.x() + 4,
            start_y + icon_h + gap,
            option.rect.width() - 8,
            text_height
        )

        # ==========================================
        # 4. 执行绘制
        # ==========================================
        painter.drawPixmap(draw_x, draw_y, scaled_pixmap)

        text = str(index.data(Qt.DisplayRole) or "")
        font_metrics = option.fontMetrics
        elided_text = font_metrics.elidedText(text, Qt.ElideRight, text_rect.width())

        if option.state & QStyle.State_Selected:
            painter.setPen(QColor(255, 255, 255))
        else:
            painter.setPen(QColor(50, 50, 50))

        painter.drawText(text_rect, Qt.AlignHCenter | Qt.AlignTop, elided_text)
        
        painter.restore()

    def _get_thumbnail(self, path: Path, size: int) -> QPixmap:
        path_str = str(path)
        if path_str in self._thumbnail_cache:
            return self._thumbnail_cache[path_str]

        # 图片文件：生成真实缩略图
        if path.is_file() and path.suffix.lower() in IMAGE_EXTS and path.exists():
            try:
                pixmap = QPixmap(path_str)
                if not pixmap.isNull():
                    scaled = pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    result = QPixmap(size, size)
                    result.fill(QColor(245, 245, 245))
                    p = QPainter(result)
                    x = (size - scaled.width()) // 2
                    y = (size - scaled.height()) // 2
                    p.drawPixmap(x, y, scaled)
                    p.end()
                    self._thumbnail_cache[path_str] = result
                    return result
            except Exception:
                pass

        # 非图片文件：生成类型图标
        result = QPixmap(size, size)
        result.fill(QColor(245, 245, 245))
        p = QPainter(result)
        icon_rect = QRect(8, 8, size - 16, size - 16)
        draw_type_icon(p, icon_rect, path)
        p.end()
        self._thumbnail_cache[path_str] = result
        return result

    def _get_placeholder_icon(self, size: int) -> QPixmap:
        """获取加载中的占位图标"""
        result = QPixmap(size, size)
        result.fill(QColor(245, 245, 245))
        p = QPainter(result)
        p.setRenderHint(QPainter.Antialiasing)

        margin = size // 4
        rect = QRect(margin, margin, size - margin * 2, size - margin * 2)
        p.setBrush(QBrush(QColor(200, 200, 200)))
        p.setPen(QPen(Qt.NoPen))
        p.drawRoundedRect(rect, 4, 4)

        p.setPen(QPen(QColor(150, 150, 150)))
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(14)
        p.setFont(font)
        p.drawText(rect, Qt.AlignCenter, "...")

        p.end()
        return result


def make_thumbnail(path: Path, size: int = 56) -> QPixmap:
    """生成文件缩略图：图片生成真实预览，其他生成彩色图标"""
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS and path.exists():
        try:
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                scaled = pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                result = QPixmap(size, size)
                result.fill(QColor(245, 245, 245))
                p = QPainter(result)
                x = (size - scaled.width()) // 2
                y = (size - scaled.height()) // 2
                p.drawPixmap(x, y, scaled)
                p.end()
                return result
        except Exception:
            pass

    result = QPixmap(size, size)
    result.fill(QColor(245, 245, 245))
    p = QPainter(result)
    icon_rect = QRect(8, 8, size - 16, size - 16)
    draw_type_icon(p, icon_rect, path)
    p.end()
    return result







class FileSortFilterModel(QSortFilterProxyModel):
    """文件排序过滤模型"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._search_text = ""
        self._type_filter = "all"

    def set_search_text(self, text: str):
        self._search_text = text.lower()
        self.invalidateFilter()

    def set_type_filter(self, type_filter: str):
        self._type_filter = type_filter
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        source_model = self.sourceModel()
        index = source_model.index(source_row, 0, source_parent)
        file_name = source_model.fileName(index).lower()
        is_dir = source_model.isDir(index)
        file_path = Path(source_model.filePath(index))

        if self._type_filter != "all":
            if self._type_filter == "folder" and not is_dir:
                return False
            ftype = get_file_type(file_path)
            if ftype != self._type_filter:
                return False

        if self._search_text and self._search_text not in file_name:
            return False

        return True

    def lessThan(self, left: QModelIndex, right: QModelIndex) -> bool:
        left_model = self.sourceModel()
        left_is_dir = left_model.isDir(left)
        right_is_dir = right_model.isDir(right)

        if left_is_dir and not right_is_dir:
            return True
        if not left_is_dir and right_is_dir:
            return False

        return left_model.filePath(left).lower() < right_model.filePath(right).lower()


class TableFileNameDelegate(QStyledItemDelegate):
    """表格视图文件名列：彩色图标 + 文件名"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._model = None

    def set_file_model(self, model: QFileSystemModel):
        self._model = model

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex):
        if not self._model:
            super().paint(painter, option, index)
            return

        # 修复：index 是 proxy 的索引，index.parent() 也是 proxy 的父索引
        # 直接传给源模型的 index() 会查错行，导致 path.name 为空
        # 正确做法：直接用 index.data() 拿文件名（QFileSystemModel.DisplayRole 就是文件名）
        file_name = index.data() or ""
        # 用源模型拿路径（先取源模型索引再拿 filePath）
        proxy_model = index.model()
        if hasattr(proxy_model, 'mapToSource'):
            source_index = proxy_model.mapToSource(index)
            path = Path(self._model.filePath(source_index))
        else:
            path = Path(self._model.filePath(self._model.index(index.row(), 0, index.parent())))

        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)

        painter.save()
        style = opt.widget.style() if opt.widget else None
        if style:
            style.drawPrimitive(QStyle.PE_PanelItemViewItem, opt, painter, opt.widget)

        icon_size = 28
        icon_y = opt.rect.y() + (opt.rect.height() - icon_size) // 2
        icon_rect = QRect(opt.rect.x() + 6, icon_y, icon_size, icon_size)
        draw_type_icon(painter, icon_rect, path)

        text_rect = QRect(opt.rect.x() + 40, opt.rect.y(), opt.rect.width() - 48, opt.rect.height())
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(13)
        painter.setFont(font)

        elided = painter.fontMetrics().elidedText(file_name, Qt.ElideRight, text_rect.width() - 4)

        if opt.state & QStyle.State_Selected:
            painter.setPen(QColor(22, 93, 255))
        else:
            painter.setPen(QColor(29, 33, 41))

        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)
        painter.restore()

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        return QSize(option.rect.width(), 36)

    def helpEvent(self, event, view, option, index):
        if event.type() == QEvent.ToolTip and self._model:
            # 修复：同 paint 方法，用 proxy.mapToSource 取正确路径
            file_name = index.data() or ""
            proxy_model = index.model()
            if hasattr(proxy_model, 'mapToSource'):
                source_index = proxy_model.mapToSource(index)
                path = Path(self._model.filePath(source_index))
            else:
                path = Path(self._model.filePath(self._model.index(index.row(), 0, index.parent())))
            QToolTip.showText(event.globalPos(), path.name, view)
            return True
        return False


class FileManagerWidget(QWidget):
    """文件管理器主组件"""

    selection_changed = Signal(list)
    ai_process_requested = Signal(str, list)

    VIEW_MODES = {
        "small": {"grid_size": QSize(80, 90), "icon_size": 32},
        "medium": {"grid_size": QSize(120, 150), "icon_size": 64},
        "large": {"grid_size": QSize(180, 210), "icon_size": 128}
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_path = FILES_ROOT
        self.selected_files = []
        self.view_mode = "list"
        self.grid_icon_mode = "medium"

        FILES_ROOT.mkdir(parents=True, exist_ok=True)

        self.init_ui()
        self.setup_models()
        self.load_directory(FILES_ROOT)

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.toolbar = self.create_toolbar()
        main_layout.addWidget(self.toolbar)

        self.breadcrumb = self.create_breadcrumb()
        main_layout.addWidget(self.breadcrumb)

        self.tab_bar = self.create_tab_bar()
        main_layout.addWidget(self.tab_bar)

        self.search_bar = self.create_search_bar()
        main_layout.addWidget(self.search_bar)

        # 视图堆叠
        self.view_stack = QStackedWidget()

        # ---- 列表模式：QTableView ----
        self.table_view = QTableView()
        self.table_view.setObjectName("fileTableView")
        self.table_view.setEditTriggers(QTableView.NoEditTriggers)
        self.table_view.setSelectionMode(QTableView.ExtendedSelection)
        self.table_view.setSelectionBehavior(QTableView.SelectRows)
        self.table_view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table_view.customContextMenuRequested.connect(self.show_context_menu)
        self.table_view.doubleClicked.connect(self.on_table_double_clicked)
        self.table_view.setAlternatingRowColors(True)
        self.table_view.setShowGrid(False)
        self.table_view.verticalHeader().setVisible(False)
        self.table_view.verticalHeader().setDefaultSectionSize(36)
        # 列宽设置：Name列弹性拉伸，Size列110px，修改时间170px
        # Type列（第2列）已隐藏，详见下方 hideColumn(2)
        self.table_view.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table_view.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
        self.table_view.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.table_view.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.table_view.setColumnWidth(1, 110)
        self.table_view.setColumnWidth(3, 170)
        self.table_view.setWordWrap(False)
        self.view_stack.addWidget(self.table_view)

        # ---- 网格模式：QListView + IconMode（虚拟化视图，性能最佳）----
        self.grid_view = QListView()
        self.grid_view.setObjectName("gridView")
        self.grid_view.setViewMode(QListView.IconMode)
        self.grid_view.setFlow(QListView.LeftToRight)
        self.grid_view.setResizeMode(QListView.Adjust)
        self.grid_view.setMovement(QListView.Static)
        self.grid_view.setSpacing(8)
        self.grid_view.setSelectionMode(QListView.ExtendedSelection)
        self.grid_view.setEditTriggers(QListView.NoEditTriggers)
        self.grid_view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid_view.customContextMenuRequested.connect(self.show_context_menu)
        self.grid_view.doubleClicked.connect(self.on_grid_double_clicked)
        self.grid_view.setIconSize(QSize(64, 64))
        self.grid_view.setGridSize(QSize(120, 150))
        self.grid_view.setSpacing(12)
        self.view_stack.addWidget(self.grid_view)

        self.view_stack.setCurrentIndex(0)
        main_layout.addWidget(self.view_stack, 1)

        self.status_bar = self.create_status_bar()
        main_layout.addWidget(self.status_bar)

    def create_toolbar(self) -> QFrame:
        toolbar = QFrame()
        toolbar.setObjectName("fileManagerToolbar")
        toolbar.setFixedHeight(48)

        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(16, 6, 16, 6)
        layout.setSpacing(6)

        self.back_btn = QPushButton(" 返回上级")
        self.back_btn.setObjectName("toolbarBtn")
        self.back_btn.setCursor(Qt.PointingHandCursor)
        self.back_btn.clicked.connect(self.go_to_parent)
        self.back_btn.setEnabled(False)
        layout.addWidget(self.back_btn)

        layout.addSpacing(12)

        self.import_btn = QPushButton(" 导入文件")
        self.import_btn.setObjectName("toolbarBtn")
        self.import_btn.setCursor(Qt.PointingHandCursor)
        self.import_btn.clicked.connect(self.import_files)
        layout.addWidget(self.import_btn)

        self.new_folder_btn = QPushButton(" 新建文件夹")
        self.new_folder_btn.setObjectName("toolbarBtn")
        self.new_folder_btn.setCursor(Qt.PointingHandCursor)
        self.new_folder_btn.clicked.connect(self.create_new_folder)
        layout.addWidget(self.new_folder_btn)

        layout.addSpacing(12)

        self.delete_btn = QPushButton(" 删除")
        self.delete_btn.setObjectName("toolbarBtn")
        self.delete_btn.setCursor(Qt.PointingHandCursor)
        self.delete_btn.clicked.connect(self.delete_selected)
        self.delete_btn.setEnabled(False)
        layout.addWidget(self.delete_btn)

        layout.addStretch()

        self.view_toggle_btn = QToolButton()
        self.view_toggle_btn.setObjectName("viewToggleBtn")
        self.view_toggle_btn.setText(" 列表")
        self.view_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.view_toggle_btn.clicked.connect(self.toggle_view)
        layout.addWidget(self.view_toggle_btn)

        self.refresh_btn = QPushButton(" 刷新")
        self.refresh_btn.setObjectName("toolbarBtn")
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.refresh)
        layout.addWidget(self.refresh_btn)

        return toolbar

    def create_breadcrumb(self) -> QFrame:
        breadcrumb = QFrame()
        breadcrumb.setObjectName("breadcrumb")
        breadcrumb.setFixedHeight(34)

        self.breadcrumb_layout = QHBoxLayout(breadcrumb)
        self.breadcrumb_layout.setContentsMargins(16, 4, 16, 4)
        self.breadcrumb_layout.setSpacing(0)

        self.breadcrumb_buttons = []
        self._build_breadcrumb_buttons(["全部文件"], [FILES_ROOT])

        self.breadcrumb_layout.addStretch()
        return breadcrumb

    def _build_breadcrumb_buttons(self, labels: list, paths: list):
        """构建面包屑按钮组"""
        # 清除旧按钮
        for btn in self.breadcrumb_buttons:
            btn.setParent(None)
            btn.deleteLater()
        self.breadcrumb_buttons.clear()

        for i, (label, path) in enumerate(zip(labels, paths)):
            # 分隔符
            if i > 0:
                sep = QLabel("›")
                sep.setObjectName("breadcrumbSep")
                sep.setStyleSheet("color: #c9cdd4; padding: 0 4px; font-size: 14px;")
                self.breadcrumb_layout.insertWidget(self.breadcrumb_layout.count() - 1, sep)
                self.breadcrumb_buttons.append(sep)

            # 按钮
            btn = QPushButton(label)
            btn.setObjectName("breadcrumbBtn")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setProperty("crumb_path", str(path))
            btn.clicked.connect(lambda checked, p=path: self.load_directory(p))

            # 最后一个（当前目录）样式不同
            if i == len(labels) - 1:
                btn.setStyleSheet("""
                    QPushButton {
                        border: none; background: transparent;
                        color: #1d2129; font-size: 14px; font-weight: 500;
                        padding: 0 4px;
                    }
                    QPushButton:hover { color: #165dff; }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        border: none; background: transparent;
                        color: #4e5969; font-size: 14px;
                        padding: 0 4px;
                    }
                    QPushButton:hover { color: #165dff; }
                """)

            self.breadcrumb_layout.insertWidget(self.breadcrumb_layout.count() - 1, btn)
            self.breadcrumb_buttons.append(btn)

    def create_tab_bar(self) -> QFrame:
        tab_frame = QFrame()
        tab_frame.setObjectName("tabBar")
        tab_frame.setFixedHeight(36)

        layout = QHBoxLayout(tab_frame)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(0)

        self.tab_buttons = []
        tabs = [
            ("全部", "all"),
        ]

        for i, (label, filter_type) in enumerate(tabs):
            btn = QPushButton(label)
            btn.setObjectName("tabBtnActive")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setProperty("filter_type", filter_type)
            btn.setEnabled(False)
            layout.addWidget(btn)
            self.tab_buttons.append(btn)

        layout.addStretch()
        return tab_frame

    def create_search_bar(self) -> QFrame:
        search_bar = QFrame()
        search_bar.setObjectName("searchBar")
        search_bar.setFixedHeight(40)

        layout = QHBoxLayout(search_bar)
        layout.setContentsMargins(16, 4, 16, 4)
        layout.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText(" 搜索文件名...")
        self.search_input.setFixedWidth(240)
        self.search_input.textChanged.connect(self.on_search_changed)
        layout.addWidget(self.search_input)

        self.clear_filter_btn = QPushButton(" 清除")
        self.clear_filter_btn.setObjectName("clearFilterBtn")
        self.clear_filter_btn.setCursor(Qt.PointingHandCursor)
        self.clear_filter_btn.setVisible(False)
        self.clear_filter_btn.clicked.connect(self.clear_filters)
        layout.addWidget(self.clear_filter_btn)

        layout.addStretch()

        self.filter_count_label = QLabel("")
        self.filter_count_label.setObjectName("filterCountLabel")
        layout.addWidget(self.filter_count_label)

        return search_bar

    def create_status_bar(self) -> QFrame:
        status_bar = QFrame()
        status_bar.setObjectName("statusBar")
        status_bar.setFixedHeight(30)

        layout = QHBoxLayout(status_bar)
        layout.setContentsMargins(16, 2, 16, 2)

        self.status_label = QLabel("共 0 项")
        self.status_label.setObjectName("statusLabel")
        layout.addWidget(self.status_label)

        layout.addStretch()

        self.selection_label = QLabel("")
        self.selection_label.setObjectName("selectionLabel")
        layout.addWidget(self.selection_label)

        return status_bar

    def setup_models(self):
        # ---- 列表模式 ----
        self.table_model = QFileSystemModel()
        self.table_model.setRootPath(str(FILES_ROOT))
        self.table_model.setFilter(QDir.AllDirs | QDir.Files | QDir.NoDotAndDotDot)
        self.table_model.setNameFilters([])

        self.table_proxy = FileSortFilterModel()
        self.table_proxy.setSourceModel(self.table_model)

        self.table_view.setModel(self.table_proxy)
        self.table_view.hideColumn(2)
        # 连接 directoryLoaded 信号，确保视图刷新
        self.table_model.directoryLoaded.connect(self._on_table_directory_loaded)

        self.table_delegate = TableFileNameDelegate()
        self.table_delegate.set_file_model(self.table_model)
        self.table_view.setItemDelegateForColumn(0, self.table_delegate)

        self.table_view.selectionModel().selectionChanged.connect(self.on_selection_changed)

        # ---- 网格模式：QListView + IconMode + GridItemDelegate ----
        self.grid_model = QFileSystemModel()
        self.grid_model.setRootPath(str(FILES_ROOT))
        self.grid_model.setFilter(QDir.AllDirs | QDir.Files | QDir.NoDotAndDotDot)

        self.grid_proxy = FileSortFilterModel()
        self.grid_proxy.setSourceModel(self.grid_model)

        self.grid_view.setModel(self.grid_proxy)

        self.grid_delegate = GridItemDelegate()
        self.grid_delegate.set_file_model(self.grid_model)
        self.grid_delegate.set_view(self.grid_view)
        self.grid_view.setItemDelegate(self.grid_delegate)

        self.grid_view.selectionModel().selectionChanged.connect(self.on_selection_changed)

    def load_directory(self, path: Path):
        self.current_path = path

        # 更新列表视图
        table_source = self.table_model.index(str(path))
        table_proxy_idx = self.table_proxy.mapFromSource(table_source)
        self.table_view.setRootIndex(table_proxy_idx)

        # 更新网格视图（QListView 自动响应模型变化）
        grid_source = self.grid_model.index(str(path))
        grid_proxy_idx = self.grid_proxy.mapFromSource(grid_source)
        self.grid_view.setRootIndex(grid_proxy_idx)

        # 渐进式加载缩略图
        self._start_progressive_loading(path)

        self.update_breadcrumb()
        self.update_status_bar()
        self.update_back_button()
        self.clear_selection()

    def _start_progressive_loading(self, path: Path):
        """开始渐进式加载目录中的图片缩略图（优化：延迟启动 + 按需加载）"""
        if not path.exists() or not path.is_dir():
            return

        try:
            paths = []
            for entry in path.iterdir():
                if not entry.name.startswith('.'):
                    paths.append(entry)
            self.grid_delegate.clear_cache()
            QTimer.singleShot(100, lambda: self.grid_delegate.start_loading(paths))
        except Exception:
            pass

    def _on_table_directory_loaded(self, path: str):
        """table_model 目录加载完成的回调"""
        idx = self.table_model.index(path)
        proxy_idx = self.table_proxy.mapFromSource(idx)
        self.table_view.viewport().update()

    def on_grid_double_clicked(self, index: QModelIndex):
        """网格视图双击事件（QListView 标准信号）"""
        if not index.isValid():
            return
        proxy_model = index.model()
        if hasattr(proxy_model, 'mapToSource'):
            source_index = proxy_model.mapToSource(index)
            path = Path(self.grid_model.filePath(source_index))
        else:
            path = Path(self.grid_model.filePath(index))

        if path.is_dir():
            self.load_directory(path)
        else:
            self.open_file_preview(path)

    def show_context_menu(self, pos):
        """显示右键上下文菜单（支持列表视图和网格视图）"""
        menu = QMenu(self)
        menu.setObjectName("contextMenu")

        # 根据当前视图模式获取索引
        if self.view_mode == "list":
            index = self.table_view.indexAt(pos)
            model, proxy = self.table_model, self.table_proxy
        else:
            index = self.grid_view.indexAt(pos)
            model, proxy = self.grid_model, self.grid_proxy

        if index.isValid():
            source = proxy.mapToSource(index)
            path = Path(model.filePath(source))

            if path.is_file():
                menu.addAction(" 打开", lambda: self.open_file_preview(path))
                menu.addSeparator()
                menu.addAction(" 重命名", lambda: self.rename_file(path))
                menu.addAction(" 删除", lambda: self.delete_files([path]))
                menu.addSeparator()

                ai_menu = menu.addMenu(" AI处理")
                ai_menu.addAction(" 证据整理", lambda: self.ai_process_requested.emit("证据整理", [path]))
                ai_menu.addAction(" 聊天时间排序", lambda: self.ai_process_requested.emit("聊天时间排序", [path]))
                ai_menu.addAction(" 转账计算", lambda: self.ai_process_requested.emit("转账计算", [path]))
            else:
                menu.addAction(" 打开文件夹", lambda: self.load_directory(path))
                menu.addSeparator()
                menu.addAction(" 重命名", lambda: self.rename_file(path))
                menu.addAction(" 删除", lambda: self.delete_files([path]))
                menu.addSeparator()

                ai_menu = menu.addMenu(" AI处理")
                ai_menu.addAction(" 证据整理", lambda: self.ai_process_requested.emit("证据整理", [path]))
                ai_menu.addAction(" 聊天时间排序", lambda: self.ai_process_requested.emit("聊天时间排序", [path]))
                ai_menu.addAction(" 转账计算", lambda: self.ai_process_requested.emit("转账计算", [path]))

        menu.exec_(self.view_stack.mapToGlobal(pos))

    def go_to_parent(self):
        if self.current_path != FILES_ROOT:
            parent = self.current_path.parent
            # 检查父目录是否在 FILES_ROOT 下（防止返回过头看到系统目录）
            try:
                parent.relative_to(FILES_ROOT)
                self.load_directory(parent)
            except ValueError:
                pass

    def update_back_button(self):
        self.back_btn.setEnabled(self.current_path != FILES_ROOT)

    def update_breadcrumb(self):
        try:
            rel = self.current_path.relative_to(FILES_ROOT)
            labels = ["全部文件"] + list(rel.parts)
            paths = [FILES_ROOT]
            current = FILES_ROOT
            for part in rel.parts:
                current = current / part
                paths.append(current)
            self._build_breadcrumb_buttons(labels, paths)
        except ValueError:
            self._build_breadcrumb_buttons(["全部文件"], [FILES_ROOT])

    def update_status_bar(self):
        count = 0
        try:
            for item in self.current_path.iterdir():
                if not item.name.startswith('.'):
                    count += 1
        except Exception:
            pass
        self.status_label.setText(f"共 {count} 项")
        self.update_selection_status()

    def update_selection_status(self):
        files = list(self.selected_files)
        count = len(files)
        if count > 0:
            total_size = 0
            for f in files:
                try:
                    if f.exists():
                        total_size += f.stat().st_size
                except (OSError, IndexError):
                    pass
            self.selection_label.setText(f"已选 {count} 项 | {self.format_size(total_size)}")
            self.delete_btn.setEnabled(True)
        else:
            self.selection_label.setText("")
            self.delete_btn.setEnabled(False)

    def format_size(self, size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"

    def toggle_view(self):
        if self.view_mode == "list":
            self.view_mode = "grid"
            self.view_toggle_btn.setText(" 列表")
            self.view_stack.setCurrentIndex(1)
        else:
            self.view_mode = "list"
            self.view_toggle_btn.setText(" 网格")
            self.view_stack.setCurrentIndex(0)

    def set_grid_icon_mode(self, mode_name: str):
        config = self.VIEW_MODES.get(mode_name)
        if not config:
            return

        self.grid_icon_mode = mode_name
        self.grid_view.setGridSize(config["grid_size"])
        self.grid_view.setIconSize(QSize(config["icon_size"], config["icon_size"]))
        self.grid_delegate.target_icon_size = config["icon_size"]
        self.grid_view.viewport().update()

    def wheelEvent(self, event):
        if event.modifiers() == Qt.ControlModifier:
            delta = event.angleDelta().y()
            modes = ["small", "medium", "large"]
            current_idx = modes.index(self.grid_icon_mode)
            
            if delta > 0 and current_idx < len(modes) - 1:
                self.set_grid_icon_mode(modes[current_idx + 1])
            elif delta < 0 and current_idx > 0:
                self.set_grid_icon_mode(modes[current_idx - 1])
        else:
            super().wheelEvent(event)

    # ============ Tab导航 ============

    def on_tab_clicked(self, btn: QPushButton):
        for b in self.tab_buttons:
            b.setObjectName("tabBtn")
        btn.setObjectName("tabBtnActive")
        for b in self.tab_buttons:
            b.setStyle(QApplication.style())
        filter_type = btn.property("filter_type")
        self.table_proxy.set_type_filter(filter_type)
        self.grid_proxy.set_type_filter(filter_type)
        self.update_filter_count()

    # ============ 搜索筛选 ============

    def on_search_changed(self, text: str):
        self.table_proxy.set_search_text(text)
        self.grid_proxy.set_search_text(text)
        self.clear_filter_btn.setVisible(bool(text))
        self.update_filter_count()

    def clear_filters(self):
        self.search_input.clear()
        if self.tab_buttons:
            self.on_tab_clicked(self.tab_buttons[0])
        self.clear_filter_btn.setVisible(False)
        self.update_filter_count()

    def update_filter_count(self):
        text = self.search_input.text()
        active_tab = None
        for b in self.tab_buttons:
            if b.objectName() == "tabBtnActive":
                active_tab = b.property("filter_type")
                break

        if text or (active_tab and active_tab != "all"):
            count = self.table_proxy.rowCount(self.table_proxy.index(str(self.current_path)))
            self.filter_count_label.setText(f"筛选结果：{count} 项")
        else:
            self.filter_count_label.setText("")

    # ============ 事件处理 ============

    def on_table_double_clicked(self, index: QModelIndex):
        source = self.table_proxy.mapToSource(index)
        path = Path(self.table_model.filePath(source))
        if path.is_dir():
            self.load_directory(path)
        else:
            self.open_file_preview(path)

    def on_selection_changed(self, selected, deselected):
        self.update_selected_files()
        self.update_selection_status()
        self.selection_changed.emit(self.selected_files)

    def update_selected_files(self):
        self.selected_files = []

        # 列表模式选中
        if self.view_stack.currentIndex() == 0:
            model, proxy, view = self.table_model, self.table_proxy, self.table_view
            seen = set()
            for index in view.selectionModel().selectedIndexes():
                source = proxy.mapToSource(index)
                path = Path(model.filePath(source))
                if path.is_file() and str(path) not in seen:
                    self.selected_files.append(path)
                    seen.add(str(path))
        # 网格模式选中（QListView 标准选中）
        else:
            model, proxy, view = self.grid_model, self.grid_proxy, self.grid_view
            seen = set()
            for index in view.selectionModel().selectedIndexes():
                source = proxy.mapToSource(index)
                path = Path(model.filePath(source))
                if str(path) not in seen:
                    self.selected_files.append(path)
                    seen.add(str(path))

    def show_context_menu(self, pos):
        menu = QMenu(self)
        menu.setObjectName("contextMenu")

        index = self.table_view.indexAt(pos)
        model, proxy = self.table_model, self.table_proxy

        if index.isValid():
            source = proxy.mapToSource(index)
            path = Path(model.filePath(source))

            if path.is_file():
                menu.addAction(" 打开", lambda: self.open_file_preview(path))
                menu.addSeparator()
                menu.addAction(" 重命名", lambda: self.rename_file(path))
                menu.addAction(" 删除", lambda: self.delete_files([path]))
                menu.addSeparator()

                ai_menu = menu.addMenu(" AI处理")
                ai_menu.addAction(" 证据整理", lambda: self.ai_process_requested.emit("证据整理", [path]))
                ai_menu.addAction(" 聊天时间排序", lambda: self.ai_process_requested.emit("聊天时间排序", [path]))
                ai_menu.addAction(" 转账计算", lambda: self.ai_process_requested.emit("转账计算", [path]))
            else:
                menu.addAction(" 打开文件夹", lambda: self.load_directory(path))
                menu.addSeparator()
                menu.addAction(" 重命名", lambda: self.rename_file(path))
                menu.addAction(" 删除", lambda: self.delete_files([path]))
                menu.addSeparator()

                ai_menu = menu.addMenu(" AI处理")
                ai_menu.addAction(" 证据整理", lambda: self.ai_process_requested.emit("证据整理", [path]))
                ai_menu.addAction(" 聊天时间排序", lambda: self.ai_process_requested.emit("聊天时间排序", [path]))
                ai_menu.addAction(" 转账计算", lambda: self.ai_process_requested.emit("转账计算", [path]))
        else:
            menu.addAction(" 导入文件", self.import_files)
            menu.addAction(" 新建文件夹", self.create_new_folder)
            menu.addSeparator()
            menu.addAction(" 刷新", self.refresh)

            if self.selected_files:
                menu.addSeparator()
                ai_menu = menu.addMenu(" AI处理选中文件")
                ai_menu.addAction(" 证据整理", lambda: self.ai_process_requested.emit("证据整理", self.selected_files))
                ai_menu.addAction(" 聊天时间排序", lambda: self.ai_process_requested.emit("聊天时间排序", self.selected_files))
                ai_menu.addAction(" 转账计算", lambda: self.ai_process_requested.emit("转账计算", self.selected_files))

        menu.exec_(QCursor.pos())

    # ============ 文件操作 ============

    def import_files(self):
        from app.import_dialog import ImportDialog
        dialog = ImportDialog(FILES_ROOT, self)
        if dialog.exec():
            # 导入成功后，跳转到根目录并强制刷新
            # （导入目标是 FILES_ROOT，所以刷新当前目录可能不对
            self.load_directory(FILES_ROOT)
            self.refresh()

    def create_new_folder(self):
        name, ok = QInputDialog.getText(self, "新建文件夹", "请输入文件夹名称：")
        if ok and name:
            new_path = self.current_path / name
            if new_path.exists():
                QMessageBox.warning(self, "提示", "文件夹已存在")
                return
            try:
                new_path.mkdir(parents=True)
                self.refresh()
            except Exception as e:
                QMessageBox.warning(self, "错误", f"创建失败：{str(e)}")

    def delete_selected(self):
        if self.selected_files:
            self.delete_files(self.selected_files)

    def _move_to_recycle_bin(self, path: Path) -> bool:
        """将文件/文件夹移到Windows回收站"""
        try:
            import ctypes
            from ctypes import wintypes

            # SHFileOperationW 结构体
            class SHFILEOPSTRUCTW(ctypes.Structure):
                _fields_ = [
                    ("hwnd", wintypes.HWND),
                    ("wFunc", wintypes.UINT),
                    ("pFrom", ctypes.c_wchar_p),
                    ("pTo", ctypes.c_wchar_p),
                    ("fFlags", wintypes.WORD),
                    ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", ctypes.c_wchar_p),
                ]

            FO_DELETE = 0x0003
            FOF_ALLOWUNDO = 0x0040
            FOF_NOCONFIRMATION = 0x0010
            FOF_SILENT = 0x0004

            # pFrom 需要以双null结尾
            path_str = str(path.absolute()) + '\0\0'

            op = SHFILEOPSTRUCTW()
            op.hwnd = None
            op.wFunc = FO_DELETE
            op.pFrom = path_str
            op.pTo = None
            op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT

            result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
            return result == 0
        except Exception:
            return False

    def delete_files(self, files: list):
        if not files:
            return
        msg = f"确定要删除选中的 {len(files)} 个项目吗？\n\n文件将移入回收站，可以从回收站恢复。"
        reply = QMessageBox.question(self, "确认删除", msg, QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            recycle_failed = []  # 回收站失败的文件
            delete_failed = []    # 永久删除也失败的文件

            # 第一步：尝试把所有文件移入回收站
            for path in files:
                try:
                    if self._move_to_recycle_bin(path):
                        continue
                    # 回收站失败，收集起来等会儿问用户
                    recycle_failed.append(path)
                except Exception as e:
                    recycle_failed.append(path)

            # 第二步：如果有回收站失败的文件，弹窗询问用户是否永久删除
            if recycle_failed:
                names = "\n".join([p.name for p in recycle_failed[:10]])
                if len(recycle_failed) > 10:
                    names += f"\n...等共 {len(recycle_failed)} 个"
                msg2 = (
                    f"以下文件移入回收站失败：\n\n{names}\n\n"
                    f"是否改为永久删除？（永久删除后无法恢复）"
                )
                reply2 = QMessageBox.question(
                    self, "回收站失败", msg2,
                    QMessageBox.Yes | QMessageBox.No
                )
                if reply2 == QMessageBox.Yes:
                    # 用户确认永久删除
                    for path in recycle_failed:
                        try:
                            if path.is_dir():
                                shutil.rmtree(path)
                            else:
                                path.unlink()
                        except Exception as e:
                            delete_failed.append(f"{path.name}: {str(e)}")
                else:
                    # 用户选择不删除，保留文件
                    pass

            # 显示删除过程中的错误
            if delete_failed:
                QMessageBox.warning(self, "部分删除失败", "\n".join(delete_failed[:5]))
            self.refresh()

    def rename_file(self, path: Path):
        new_name, ok = QInputDialog.getText(self, "重命名", "请输入新名称：", text=path.name)
        if ok and new_name and new_name != path.name:
            new_path = path.parent / new_name
            if new_path.exists():
                QMessageBox.warning(self, "提示", "名称已存在")
                return
            try:
                path.rename(new_path)
                self.refresh()
            except Exception as e:
                QMessageBox.warning(self, "错误", f"重命名失败：{str(e)}")

    def open_file_preview(self, path: Path):
        ext = path.suffix.lower()
        if ext in IMAGE_EXTS or ext in PDF_EXTS:
            from app.preview_dialog import PreviewDialog
            dialog = PreviewDialog(path, self.get_sibling_files(path), self)
            dialog.exec()
        else:
            QDesktopServices.openUrl(path.as_uri())

    def get_sibling_files(self, path: Path) -> list:
        siblings = []
        for item in path.parent.iterdir():
            if item.is_file() and item.suffix.lower() in (IMAGE_EXTS | PDF_EXTS):
                siblings.append(item)
        return sorted(siblings)

    def refresh(self):
        """强制刷新文件列表

        解决子线程复制文件后 QFileSystemModel 缓存不更新的问题：
        1. 延迟 150ms，等待磁盘写入完成
        2. 重置 table_model 和 grid_model 的根路径，强制重新扫描磁盘
        3. 重新加载当前目录
        """
        QTimer.singleShot(150, self._do_refresh)

    def _do_refresh(self):
        """执行实际的刷新操作"""
        path_str = str(self.current_path)

        # 重置列表视图模型（QTableView 依赖 Model 自动刷新）
        self.table_model.setRootPath("")
        self.table_model.setRootPath(path_str)

        # 网格视图直接读磁盘，不依赖 Model 缓存
        # 但也重置一下 grid_model，保持 directoryLoaded 信号可用
        self.grid_model.setRootPath("")
        self.grid_model.setRootPath(path_str)

        # 重新加载当前目录（QListView 会自动响应模型变化）
        self.load_directory(self.current_path)

    def _get_all_files_recursive(self, path: Path) -> list:
        """递归获取文件夹下所有文件（不包含子文件夹本身）

        Args:
            path: 文件夹路径或文件路径
        Returns:
            文件路径列表
        """
        files = []
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            for item in path.rglob('*'):
                if item.is_file() and not item.name.startswith('.'):
                    files.append(item)
        return files

    def get_selected_files(self) -> list:
        """获取选中的文件（文件夹会递归展开）

        如果选中的是文件夹，返回该文件夹下所有文件（递归）。
        如果选中的是文件，直接返回。
        多选时合并所有文件。
        """
        all_files = []
        seen = set()
        for path in self.selected_files:
            if path.is_file():
                if str(path) not in seen:
                    all_files.append(path)
                    seen.add(str(path))
            elif path.is_dir():
                for f in self._get_all_files_recursive(path):
                    if str(f) not in seen:
                        all_files.append(f)
                        seen.add(str(f))
        return all_files

    def clear_selection(self):
        self.table_view.clearSelection()
        self.grid_view.clearSelection()
        self.selected_files = []
        self.update_selection_status()

    def select_all(self):
        """全选当前视图中的所有文件"""
        if self.view_stack.currentIndex() == 0:
            # 列表模式
            self.table_view.selectAll()
            self.update_selected_files()
        else:
            # 网格模式
            self.grid_view.selectAll()
            self.update_selected_files()
        self.update_selection_status()
        self.selection_changed.emit(self.selected_files)

    def keyPressEvent(self, event):
        """键盘快捷键"""
        if event.key() == Qt.Key_A and event.modifiers() & Qt.ControlModifier:
            self.select_all()
            return
        super().keyPressEvent(event)
