import os
import sys
from pathlib import Path

os.environ['PYSIDE_DISABLE_INSPECT'] = '1'
os.environ['QT_QPA_PLATFORM_PLUGIN_PATH'] = ''

backend_dir = str(Path(__file__).resolve().parent / 'backend')
sys.path.insert(0, backend_dir)

from app.main import main

if __name__ == "__main__":
    main()
