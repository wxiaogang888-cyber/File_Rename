# -*- coding: utf-8 -*-
"""
工具函数模块
"""
from pathlib import Path


def get_resource_path(relative_path: str) -> Path:
    """
    获取资源文件的绝对路径
    
    Args:
        relative_path: 相对于 app 目录的路径
        
    Returns:
        Path: 资源文件的绝对路径
    """
    app_dir = Path(__file__).parent
    return app_dir / relative_path
