import os
import sys
from pathlib import Path

os.environ['PYSIDE_DISABLE_INSPECT'] = '1'

from PySide6.QtCore import QThread, Signal

backend_path = str(Path(__file__).resolve().parent.parent / 'backend')
if backend_path not in sys.path:
    sys.path.insert(0, backend_path)


class ProcessWorker(QThread):
    log_signal = Signal(str, str)
    progress_signal = Signal(int, int)
    finished_signal = Signal(bool, str)

    def __init__(self, file_list, options, case_info=None):
        super().__init__()
        self.file_list = file_list  # 文件路径列表
        self.options = options
        self.case_info = case_info

    def run(self):
        try:
            from dotenv import load_dotenv
            env_path = Path(__file__).resolve().parent.parent / '.env'
            if env_path.exists():
                load_dotenv(env_path)

            from gess.modules.classifier import FileClassifier

            classifier = FileClassifier()

            def log_callback(msg, color=None):
                color_map = {
                    'green': '#27ae60',
                    'red': '#e74c3c',
                    'blue': '#3498db',
                    'orange': '#f39c12',
                    'gray': '#95a5a6'
                }
                self.log_signal.emit(msg, color_map.get(color, '#2c3e50'))

            def progress_callback(current, total):
                self.progress_signal.emit(current, total)

            # 确定输出目录（基于第一个文件的父目录）
            if self.file_list:
                first_file = Path(self.file_list[0])
                output_base = first_file.parent / "处理结果"
            else:
                self.log_signal.emit("❌ 没有文件需要处理", "#e74c3c")
                self.finished_signal.emit(False, "没有文件")
                return

            self.log_signal.emit(f"🚀 开始处理 {len(self.file_list)} 个文件", "#2c3e50")
            self.log_signal.emit(f"📂 输出目录: {output_base}", "#3498db")
            self.log_signal.emit("", "")

            output_folder, _, _ = classifier.process_files(
                self.file_list,
                output_base,
                batch_size=10,
                auto_classify=self.options.get('auto_classify', True),
                process_chat=self.options.get('process_chat', False),
                process_transfer=self.options.get('process_transfer', False),
                generate_evidence_catalog=self.options.get('generate_evidence_catalog', False),
                generate_complaint=self.options.get('generate_complaint', False),
                generate_legal_opinion=self.options.get('generate_legal_opinion', False),
                generate_evidence_checklist=self.options.get('generate_evidence_checklist', False),
                log_callback=log_callback,
                progress_callback=progress_callback,
                case_info=self.case_info
            )

            self.log_signal.emit("", "")
            self.log_signal.emit(f"🎉 处理完成！结果保存在: {output_folder}", "#27ae60")
            self.finished_signal.emit(True, str(output_folder))

        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            self.log_signal.emit(f"❌ 处理出错: {str(e)}", "#e74c3c")
            self.log_signal.emit(error_detail, "#95a5a6")
            self.finished_signal.emit(False, str(e))
