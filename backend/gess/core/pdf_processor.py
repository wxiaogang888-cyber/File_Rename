# ==============================================
# PDF处理器
# ==============================================
import sys
from pathlib import Path

_backend_dir = str(Path(__file__).resolve().parent.parent.parent)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

from gess.config import PDF_DPI

try:
    import fitz
except:
    fitz = None


class PDFProcessor:
    def __init__(self):
        self.has_fitz = fitz is not None

    def get_page_count(self, pdf_path):
        if not self.has_fitz:
            return 0
        try:
            doc = fitz.open(pdf_path)
            cnt = len(doc)
            doc.close()
            return cnt
        except:
            return 0

    def page_to_image(self, pdf_path, page_num, output_path):
        if not self.has_fitz:
            return False
        try:
            doc = fitz.open(pdf_path)
            page = doc[page_num]
            zoom = PDF_DPI / 72
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)
            pix.save(str(output_path))
            doc.close()
            return True
        except:
            return False


pdf_processor = PDFProcessor()