# ==============================================
# 数据模型 - 案件信息
# ==============================================
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime


@dataclass
class CaseInfo:
    """案件信息"""
    id: str = ""
    name: str = ""
    type: str = "其他"
    path: str = ""
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    folders: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "CaseInfo":
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            type=data.get("type", "其他"),
            path=data.get("path", ""),
            created_at=data.get("createdAt", data.get("created_at")),
            updated_at=data.get("updatedAt", data.get("updated_at")),
            folders=data.get("folders", [])
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "path": self.path,
            "createdAt": self.created_at or datetime.now().isoformat(),
            "updatedAt": self.updated_at or datetime.now().isoformat(),
            "folders": self.folders
        }