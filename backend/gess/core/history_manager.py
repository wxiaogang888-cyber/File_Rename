# ==============================================
# 处理历史记录管理器 - 记录每次处理的时间、结果
# ==============================================

import json
import os
from pathlib import Path
from datetime import datetime
from collections import OrderedDict


class HistoryManager:
    """处理历史记录管理器"""
    
    def __init__(self):
        self.history_file = Path.home() / ".gess_history.json"
        self.max_history = 50  # 最大保存记录数
        self.history = self._load_history()
    
    def _load_history(self):
        """加载历史记录"""
        if self.history_file.exists():
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    return json.load(f, object_pairs_hook=OrderedDict)
            except:
                return OrderedDict()
        return OrderedDict()
    
    def _save_history(self):
        """保存历史记录"""
        # 限制记录数量
        while len(self.history) > self.max_history:
            # 删除最旧的记录
            oldest_key = next(iter(self.history.keys()))
            del self.history[oldest_key]
        
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存历史记录失败: {e}")
    
    def add_record(self, source_folder, output_folder, statistics, options_used, error=None):
        """添加处理记录
        
        Args:
            source_folder: 源文件夹路径
            output_folder: 输出文件夹路径
            statistics: 统计信息字典
            options_used: 使用的选项
            error: 错误信息（如有）
        """
        record_id = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        record = {
            "record_id": record_id,
            "timestamp": datetime.now().isoformat(),
            "source_folder": str(source_folder),
            "output_folder": str(output_folder),
            "statistics": statistics,
            "options_used": options_used,
            "status": "success" if not error else "failed",
            "error": str(error) if error else None
        }
        
        # 添加到历史记录（最新的放在前面）
        new_history = OrderedDict()
        new_history[record_id] = record
        new_history.update(self.history)
        self.history = new_history
        
        self._save_history()
    
    def get_all_records(self):
        """获取所有历史记录"""
        return list(self.history.values())
    
    def get_record(self, record_id):
        """获取单条记录"""
        return self.history.get(record_id)
    
    def delete_record(self, record_id):
        """删除记录"""
        if record_id in self.history:
            del self.history[record_id]
            self._save_history()
            return True
        return False
    
    def clear_history(self):
        """清空所有记录"""
        self.history = OrderedDict()
        self._save_history()
    
    def get_recent_records(self, count=10):
        """获取最近的记录"""
        records = list(self.history.values())
        return records[:count]


# 全局实例
history_manager = HistoryManager()