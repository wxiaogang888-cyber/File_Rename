# ==============================================
# 数据模型 - 证据分类结果
# ==============================================
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Any


@dataclass
class ClassifyResult:
    """分类识别结果"""
    category: str = "其他"
    content: str = ""
    remark: str = ""
    confidence: str = "低"

    def to_chinese_dict(self) -> dict:
        """转换为中文键名字典（用于 JSON 输出）"""
        return {
            "分类": self.category,
            "核心内容": self.content,
            "补充备注": self.remark,
            "置信度": self.confidence
        }

    @classmethod
    def from_chinese_dict(cls, data: dict) -> "ClassifyResult":
        """从中文键名字典创建"""
        return cls(
            category=data.get("分类", "其他"),
            content=data.get("核心内容", ""),
            remark=data.get("补充备注", ""),
            confidence=data.get("置信度", "低")
        )

    @classmethod
    def fallback(cls) -> "ClassifyResult":
        """创建识别失败的兜底结果"""
        return cls(category="其他", content="识别失败", confidence="低")


@dataclass
class ChatRecord:
    """聊天记录"""
    time: str = "无"
    sender: str = ""
    content: str = ""
    full_text: str = ""
    has_time: bool = False
    source_file: str = ""

    def to_chinese_dict(self) -> dict:
        return {
            "时间": self.time,
            "发送人": self.sender,
            "核心内容": self.content,
            "全部聊天": self.full_text,
            "有时间标记": "是" if self.has_time else "否",
            "来源文件": self.source_file
        }

    @classmethod
    def from_chinese_dict(cls, data: dict) -> "ChatRecord":
        return cls(
            time=data.get("时间", "无"),
            content=data.get("核心内容", ""),
            full_text=data.get("全部聊天", ""),
            has_time=data.get("有时间标记", "否") == "是",
            source_file=data.get("来源文件", "")
        )


@dataclass
class TransferRecord:
    """转账记录"""
    trans_type: str = "未知"  # 支出/收入/退款
    counterparty: str = "未知"
    amount: float = 0.0
    status: str = "失败"
    time: str = "未知"
    source_file: str = ""
    remark: str = ""

    def to_chinese_dict(self) -> dict:
        return {
            "类型": self.trans_type,
            "对方": self.counterparty,
            "金额(元)": self.amount,
            "状态": self.status,
            "时间": self.time,
            "来源文件": self.source_file,
            "备注": self.remark
        }

    @classmethod
    def from_chinese_dict(cls, data: dict) -> "TransferRecord":
        return cls(
            trans_type=data.get("类型", "未知"),
            counterparty=data.get("对方", "未知"),
            amount=float(data.get("金额(元)", 0.0)),
            status=data.get("状态", "失败"),
            time=data.get("时间", "未知"),
            source_file=data.get("来源文件", ""),
            remark=data.get("备注", "")
        )


@dataclass
class EvidenceDetail:
    """证据详实内容"""
    filename: str = ""
    full_text: str = ""
    key_info: str = ""
    evidence_point: str = ""

    def to_chinese_dict(self) -> dict:
        return {
            "文件名": self.filename,
            "全部可见文字": self.full_text,
            "关键信息": self.key_info,
            "证据要点": self.evidence_point
        }

    @classmethod
    def from_chinese_dict(cls, data: dict) -> "EvidenceDetail":
        return cls(
            filename=data.get("文件名", ""),
            full_text=data.get("全部可见文字", ""),
            key_info=data.get("关键信息", ""),
            evidence_point=data.get("证据要点", "")
        )