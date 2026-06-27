import os
import sys
from pathlib import Path

os.environ['PYSIDE_DISABLE_INSPECT'] = '1'

import pandas
import openpyxl
import fitz
import requests
import dotenv

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont
from app.main_window import MainWindow
from app.utils import get_resource_path


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("归档猫")
    app.setApplicationDisplayName("归档猫 - 智能归档工具")

    icon_path = get_resource_path('resources/icon.png')
    if icon_path.exists():
        from PySide6.QtGui import QIcon
        app.setWindowIcon(QIcon(str(icon_path)))

    font = QFont("Microsoft YaHei UI", 9)
    app.setFont(font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
