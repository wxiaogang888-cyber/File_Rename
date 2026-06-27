# ==============================================
# 案件管理模块
# 负责案件文件夹的创建、识别、加载和管理
# ==============================================
import os
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

from gess.config import CATEGORIES


class CaseManager:
    """案件管理器：管理案件的创建、识别、加载"""
    
    # 案件配置目录名称（隐藏目录）
    CASE_CONFIG_DIR = ".gess_case"
    
    # 配置文件名称
    CASE_INFO_FILE = "case_info.json"
    EVIDENCE_INDEX_FILE = "evidence_index.json"
    
    # 分类汇总目录
    SUMMARIES_DIR = "summaries"
    
    # 预设目录结构
    DEFAULT_DIRS = [
        "原始证据",       # 用户存放原始证据文件
        "处理结果",       # 处理后的文件
        "生成文书",       # AI生成的法律文书
        "工作笔记"        # 用户工作笔记
    ]
    
    # 支持的证据分类
    EVIDENCE_CATEGORIES = [
        "聊天记录",
        "转账记录",
        "合同协议",
        "发票收据",
        "身份证件",
        "其他"
    ]
    
    def __init__(self):
        self.current_case = None  # 当前打开的案件
        self.case_info = {}       # 当前案件信息
    
    def is_case_folder(self, folder_path: str) -> bool:
        """判断一个文件夹是否是案件文件夹（检测是否存在 .gess_case/ 目录）"""
        case_config_path = Path(folder_path) / self.CASE_CONFIG_DIR
        return case_config_path.exists() and case_config_path.is_dir()
    
    def create_case(self, case_name: str, case_folder: str, case_info: Dict = None) -> bool:
        """
        创建新案件
        :param case_name: 案件名称
        :param case_folder: 案件文件夹路径
        :param case_info: 案件信息字典
        :return: 是否创建成功
        """
        try:
            # 创建案件根目录
            case_path = Path(case_folder) / case_name
            case_path.mkdir(parents=True, exist_ok=True)
            
            # 创建配置目录
            config_path = case_path / self.CASE_CONFIG_DIR
            config_path.mkdir(exist_ok=True)
            
            # 创建预设目录
            for dir_name in self.DEFAULT_DIRS:
                (case_path / dir_name).mkdir(exist_ok=True)
            
            # 创建案件信息文件
            default_info = {
                "案件名称": case_name,
                "案件类型": "",
                "案号": "",
                "当事人": {
                    "原告": {"姓名": "", "身份证": "", "联系方式": ""},
                    "被告": {"姓名": "", "身份证": "", "联系方式": ""},
                    "第三人": []
                },
                "案情描述": "",
                "诉讼请求": [],
                "创建时间": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "最后更新": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "版本": "1.0"
            }
            
            if case_info:
                default_info.update(case_info)
            
            self._save_case_info(case_path, default_info)
            
            # 创建证据索引文件
            self._create_evidence_index(case_path)
            
            self.current_case = case_path
            self.case_info = default_info
            
            return True
        except Exception as e:
            print(f"创建案件失败: {e}")
            return False
    
    def open_case(self, case_folder: str) -> bool:
        """
        打开已有的案件
        :param case_folder: 案件文件夹路径
        :return: 是否打开成功
        """
        if not self.is_case_folder(case_folder):
            return False
        
        try:
            case_path = Path(case_folder)
            
            # 加载案件信息
            self.case_info = self._load_case_info(case_path)
            
            # 验证证据索引文件
            self._ensure_evidence_index(case_path)
            
            self.current_case = case_path
            
            return True
        except Exception as e:
            print(f"打开案件失败: {e}")
            return False
    
    def update_case_info(self, updates: Dict) -> bool:
        """
        更新案件信息
        :param updates: 要更新的字段字典
        :return: 是否更新成功
        """
        if not self.current_case:
            return False
        
        try:
            self.case_info.update(updates)
            self.case_info["最后更新"] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            self._save_case_info(self.current_case, self.case_info)
            return True
        except Exception as e:
            print(f"更新案件信息失败: {e}")
            return False
    
    def get_case_info(self) -> Dict:
        """获取当前案件信息"""
        return self.case_info
    
    def get_case_path(self) -> Optional[Path]:
        """获取当前案件路径"""
        return self.current_case
    
    def get_evidence_folders(self) -> List[str]:
        """获取证据相关文件夹路径"""
        if not self.current_case:
            return []
        
        folders = []
        for dir_name in ["原始证据", "处理结果"]:
            folder_path = self.current_case / dir_name
            if folder_path.exists():
                folders.append(str(folder_path))
        return folders
    
    def get_all_cases(self, search_path: str = None) -> List[Dict]:
        """
        搜索所有案件文件夹
        :param search_path: 搜索路径，默认为用户文档目录
        :return: 案件列表 [{名称, 路径, 创建时间, 最后更新}]
        """
        if not search_path:
            search_path = str(Path.home() / "Documents")
        
        cases = []
        try:
            for item in Path(search_path).iterdir():
                if item.is_dir() and self.is_case_folder(item):
                    case_info = self._load_case_info(item)
                    cases.append({
                        "名称": case_info.get("案件名称", item.name),
                        "路径": str(item),
                        "创建时间": case_info.get("创建时间", ""),
                        "最后更新": case_info.get("最后更新", ""),
                        "案件类型": case_info.get("案件类型", "")
                    })
        except Exception as e:
            print(f"搜索案件失败: {e}")
        
        return sorted(cases, key=lambda x: x["最后更新"], reverse=True)
    
    def _save_case_info(self, case_path: Path, info: Dict):
        """保存案件信息到文件"""
        info_path = case_path / self.CASE_CONFIG_DIR / self.CASE_INFO_FILE
        with open(info_path, 'w', encoding='utf-8') as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
    
    def _load_case_info(self, case_path: Path) -> Dict:
        """从文件加载案件信息"""
        info_path = case_path / self.CASE_CONFIG_DIR / self.CASE_INFO_FILE
        if info_path.exists():
            with open(info_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def _create_evidence_index(self, case_path: Path):
        """创建证据索引文件"""
        index_path = case_path / self.CASE_CONFIG_DIR / self.EVIDENCE_INDEX_FILE
        index_data = {
            "证据总数": 0,
            "分类统计": {},
            "证据列表": [],
            "创建时间": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "最后更新": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        with open(index_path, 'w', encoding='utf-8') as f:
            json.dump(index_data, f, ensure_ascii=False, indent=2)
    
    def _ensure_evidence_index(self, case_path: Path):
        """确保证据索引文件存在"""
        index_path = case_path / self.CASE_CONFIG_DIR / self.EVIDENCE_INDEX_FILE
        if not index_path.exists():
            self._create_evidence_index(case_path)
    
    def update_evidence_index(self, evidence_list: List[Dict], category_stats: Dict):
        """更新证据索引"""
        if not self.current_case:
            return False
        
        try:
            index_path = self.current_case / self.CASE_CONFIG_DIR / self.EVIDENCE_INDEX_FILE
            index_data = {
                "证据总数": len(evidence_list),
                "分类统计": category_stats,
                "证据列表": evidence_list,
                "创建时间": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "最后更新": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            with open(index_path, 'w', encoding='utf-8') as f:
                json.dump(index_data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"更新证据索引失败: {e}")
            return False
    
    def load_evidence_index(self) -> Dict:
        """加载证据索引"""
        if not self.current_case:
            return {"证据列表": [], "分类统计": {}}
        
        index_path = self.current_case / self.CASE_CONFIG_DIR / self.EVIDENCE_INDEX_FILE
        if index_path.exists():
            with open(index_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"证据列表": [], "分类统计": {}}
    
    def _get_summaries_dir(self) -> Path:
        """获取分类汇总目录路径"""
        if not self.current_case:
            return None
        summaries_dir = self.current_case / self.CASE_CONFIG_DIR / self.SUMMARIES_DIR
        summaries_dir.mkdir(exist_ok=True)
        return summaries_dir
    
    def save_category_summary(self, category: str, summary_data: Dict):
        """保存分类汇总文件"""
        summaries_dir = self._get_summaries_dir()
        if not summaries_dir:
            return False
        
        try:
            summary_file = summaries_dir / f"{category}.json"
            summary_data["更新时间"] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            summary_data["分类名称"] = category
            with open(summary_file, 'w', encoding='utf-8') as f:
                json.dump(summary_data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"保存分类汇总失败: {e}")
            return False
    
    def load_category_summary(self, category: str) -> Dict:
        """加载分类汇总文件"""
        summaries_dir = self._get_summaries_dir()
        if not summaries_dir:
            return {"分类名称": category, "证据列表": [], "汇总摘要": ""}
        
        summary_file = summaries_dir / f"{category}.json"
        if summary_file.exists():
            with open(summary_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"分类名称": category, "证据列表": [], "汇总摘要": ""}
    
    def load_all_category_summaries(self) -> Dict:
        """加载所有分类汇总"""
        summaries_dir = self._get_summaries_dir()
        if not summaries_dir:
            return {}
        
        all_summaries = {}
        for category in self.EVIDENCE_CATEGORIES:
            all_summaries[category] = self.load_category_summary(category)
        
        # 加载自定义分类
        try:
            for item in summaries_dir.iterdir():
                if item.is_file() and item.suffix == '.json':
                    category = item.stem
                    if category not in self.EVIDENCE_CATEGORIES:
                        all_summaries[category] = self.load_category_summary(category)
        except Exception as e:
            print(f"加载所有分类汇总失败: {e}")
        
        return all_summaries
    
    def get_global_evidence_summary(self) -> Dict:
        """获取全局证据汇总（用于AI生成文书）"""
        all_summaries = self.load_all_category_summaries()
        
        global_summary = {
            "案件信息": self.case_info,
            "分类汇总": all_summaries,
            "统计信息": {
                "总证据数": sum(len(summary.get("证据列表", [])) for summary in all_summaries.values()),
                "分类数": len([s for s in all_summaries.values() if len(s.get("证据列表", [])) > 0]),
                "更新时间": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        }
        
        return global_summary
    
    def clear_all_summaries(self):
        """清空所有分类汇总（用于重新处理）"""
        summaries_dir = self._get_summaries_dir()
        if not summaries_dir:
            return
        
        try:
            for item in summaries_dir.iterdir():
                if item.is_file() and item.suffix == '.json':
                    item.unlink()
            print("所有分类汇总已清空")
        except Exception as e:
            print(f"清空分类汇总失败: {e}")
    
    def invalidate_affected_caches(self, changed_files: list):
        """根据变动的文件，删除受影响的分类汇总 JSON 和下游缓存
        
        :param changed_files: 变动的文件路径列表
        :return: 受影响的分类名称列表
        """
        if not self.current_case:
            return []
        
        result_dir = self.current_case / "处理结果"
        docs_dir = self.current_case / "生成文书"
        
        # 确定受影响的分类（通过文件路径所在文件夹名）
        affected = set()
        for f in changed_files:
            f_path = Path(f)
            parent_name = f_path.parent.name
            if parent_name in CATEGORIES:
                affected.add(parent_name)
        
        if not affected:
            return []
        
        # 1. 删除受影响的分类汇总 JSON
        for cat in affected:
            cache_file = result_dir / cat / f"{cat}_汇总.json"
            if cache_file.exists():
                cache_file.unlink()
                print(f"已删除缓存: {cache_file}")
        
        # 2. 删除下游缓存（全证据汇总、事实法律证据、案件抗辩与裁决）
        for name in ["全证据汇总.json", "事实法律证据.json", "案件抗辩与裁决.json"]:
            downstream = docs_dir / name
            if downstream.exists():
                downstream.unlink()
                print(f"已删除下游缓存: {downstream}")
        
        return list(affected)
    
    def detect_evidence_changes(self, folder_path: str = None) -> Dict:
        """
        检测证据文件夹的变化
        :param folder_path: 要检测的文件夹路径，默认为原始证据目录
        :return: 变化信息 {"新增": [], "删除": [], "修改": []}
        """
        if not self.current_case:
            return {"新增": [], "删除": [], "修改": []}
        
        if not folder_path:
            folder_path = str(self.current_case / "原始证据")
        
        # 获取当前索引中的文件信息
        index = self.load_evidence_index()
        existing_files = {}
        for evidence in index.get("证据列表", []):
            original_path = evidence.get("原始路径", "")
            if original_path:
                existing_files[original_path] = evidence
        
        # 扫描当前文件夹中的文件
        current_files = {}
        try:
            for item in Path(folder_path).rglob('*.*'):
                if item.is_file():
                    current_files[str(item)] = {
                        "路径": str(item),
                        "修改时间": item.stat().st_mtime,
                        "大小": item.stat().st_size
                    }
        except Exception as e:
            print(f"扫描文件夹失败: {e}")
            return {"新增": [], "删除": [], "修改": []}
        
        # 计算变化
        existing_paths = set(existing_files.keys())
        current_paths = set(current_files.keys())
        
        new_files = current_paths - existing_paths
        deleted_files = existing_paths - current_paths
        
        # 检测修改的文件（通过修改时间）
        modified_files = []
        common_paths = existing_paths & current_paths
        for path in common_paths:
            existing_mtime = existing_files[path].get("修改时间", 0)
            current_mtime = current_files[path]["修改时间"]
            if current_mtime > existing_mtime:
                modified_files.append(path)
        
        return {
            "新增": list(new_files),
            "删除": list(deleted_files),
            "修改": modified_files
        }
    
    def has_changes(self) -> bool:
        """检查是否有未处理的证据变化"""
        changes = self.detect_evidence_changes()
        return len(changes["新增"]) > 0 or len(changes["删除"]) > 0 or len(changes["修改"]) > 0


# 创建全局案件管理器实例
case_manager = CaseManager()