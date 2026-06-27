"""
time_parser.py - 时间解析工具函数
从 classifier.py 提取的时间处理工具
"""
import re
from datetime import datetime, timedelta


def parse_time(time_str):
    """将各种时间格式统一解析为 datetime 对象

    支持格式：
    - 纯数字: 06-11 20:47, 2024-06-11 20:47:00
    - 中文: 6月11日 星期四 20:47, 2024年6月11日 20:47
    - AI语义推测: 06-11 20:52:00

    返回: datetime 对象，解析失败返回 datetime(9999,1,1)
    """
    if not time_str or time_str.startswith("未知"):
        return datetime(9999, 1, 1)

    # 兜底：如果AI返回了多个时间，只取第一个
    time_str = re.split(r'[、；;，,\n]', time_str)[0].strip()
    time_str = re.split(r'[-~～]', time_str)[0].strip()

    # 去掉"星期X"等中文修饰
    cleaned = re.sub(r'\s*星期[一二三四五六日天]\s*', ' ', time_str)
    # 逐步替换中文日期为数字格式
    cleaned = re.sub(r'(\d{4})年', r'\1-', cleaned)
    cleaned = re.sub(r'(\d{1,2})月(\d{1,2})日', lambda m: f"{int(m.group(1)):02d}-{int(m.group(2)):02d}", cleaned)
    cleaned = re.sub(r'(\d{1,2})月', lambda m: f"{int(m.group(1)):02d}-", cleaned)
    cleaned = re.sub(r'(\d{1,2})日', lambda m: f"{int(m.group(1)):02d}", cleaned)
    # 归一化空格
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()

    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d',
                 '%m-%d %H:%M:%S', '%m-%d %H:%M', '%m-%d'):
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    return datetime(9999, 1, 1)


def adjust_time(time_str, delta_seconds):
    """对时间字符串做秒级微调

    解析时间字符串 → 加/减秒 → 返回调整后的时间字符串。
    如果解析失败，返回原始字符串。
    """
    dt = parse_time(time_str)
    if dt.year == 9999:
        return time_str
    dt = dt + timedelta(seconds=delta_seconds)
    if dt.year >= 2000:
        return f"{dt.year}年{dt.month:02d}月{dt.day:02d}日 {dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"
    else:
        return f"{dt.month:02d}月{dt.day:02d}日 {dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"


def format_time_str(time_str):
    """将各种时间字符串统一格式化为 MM-DD HH:MM 格式"""
    if not time_str or time_str in ("无", "未知"):
        return "未知时间"
    dt = parse_time(time_str)
    if dt.year == 9999:
        return time_str[:20]  # 保留原始前20字符
    # 返回标准格式
    if dt.year >= 2000:
        return f"{dt.year}-{dt.month:02d}-{dt.day:02d} {dt.hour:02d}:{dt.minute:02d}"
    return f"{dt.month:02d}-{dt.day:02d} {dt.hour:02d}:{dt.minute:02d}"
