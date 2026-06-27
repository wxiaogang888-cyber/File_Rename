import os
import re
from pathlib import Path
from typing import Dict, Optional


class PromptManager:
    """
    提示词管理器 - 统一管理所有AI功能的提示词
    
    特性：
    1. 单例模式，全局共享
    2. 按需加载，首次访问时读取文件
    3. 内存缓存，避免重复IO
    4. 支持模板变量渲染（Python format风格）
    5. 支持版本号读取
    6. 支持热更新（clear_cache后重新加载）
    """

    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls, *args, **kwargs)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        
        self._prompts_dir = Path(__file__).resolve().parent
        self._cache: Dict[str, str] = {}
        self._versions: Dict[str, str] = {}
        self._file_modified: Dict[str, float] = {}

    def _load_prompt(self, key: str) -> str:
        """从文件加载提示词"""
        file_name = f"{key}.txt"
        file_path = self._prompts_dir / file_name
        
        if not file_path.exists():
            raise FileNotFoundError(f"提示词文件不存在: {file_path}")

        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read().strip()

        self._cache[key] = content
        self._file_modified[key] = file_path.stat().st_mtime
        
        version = self._extract_version(content)
        if version:
            self._versions[key] = version

        return content

    def _extract_version(self, content: str) -> Optional[str]:
        """从内容中提取版本号"""
        for line in content.split('\n')[:3]:
            if line.startswith('# version:'):
                return line.split(':', 1)[1].strip()
        return None

    def get(self, key: str, **kwargs) -> str:
        """获取提示词并渲染模板变量
        
        Args:
            key: 提示词文件名（不含 .txt 后缀）
            **kwargs: 模板变量（如 n=5, category="聊天记录"）
            
        Returns:
            渲染后的完整提示词文本
        """
        if key not in self._cache:
            self._load_prompt(key)

        content = self._cache[key]
        
        if kwargs:
            pattern = re.compile(r'\{([a-zA-Z_][a-zA-Z0-9_]*)\}')
            
            def replace_match(match):
                var_name = match.group(1)
                if var_name in kwargs:
                    return str(kwargs[var_name])
                return match.group(0)
            
            return pattern.sub(replace_match, content)
        return content

    def get_version(self, key: str) -> Optional[str]:
        """获取提示词版本号"""
        if key not in self._versions:
            try:
                self._load_prompt(key)
            except FileNotFoundError:
                return None
        return self._versions.get(key)

    def clear_cache(self, key: str = None):
        """清除缓存，下次访问时重新加载
        
        Args:
            key: 提示词key，如果为None则清除所有缓存
        """
        if key:
            self._cache.pop(key, None)
            self._versions.pop(key, None)
            self._file_modified.pop(key, None)
        else:
            self._cache.clear()
            self._versions.clear()
            self._file_modified.clear()

    def list_prompts(self) -> Dict[str, Optional[str]]:
        """列出所有已加载的提示词及其版本"""
        return {key: self._versions.get(key) for key in self._cache}

    def check_updates(self) -> Dict[str, bool]:
        """检查文件是否有更新（比较修改时间）"""
        updates = {}
        for key, mtime in self._file_modified.items():
            file_path = self._prompts_dir / f"{key}.txt"
            if file_path.exists() and file_path.stat().st_mtime > mtime:
                updates[key] = True
        return updates


prompt_manager = PromptManager()
