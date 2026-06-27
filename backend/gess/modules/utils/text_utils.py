"""
text_utils.py - 文本处理工具函数
从 classifier.py 提取的纯文本处理工具
"""
import re


def clean_text(text):
    """清理文本：移除非法文件名字符，限制长度"""
    if not text:
        return ""
    text = re.sub(r'[\\/:*?"<>|\s（）【】\[\]{}]', '', str(text))
    return text[:20]


def clean_for_match(text):
    """清理文本用于上下文匹配：只保留文字和标点符号，忽略换行、空格等格式差异"""
    if not text:
        return ""
    return re.sub(r'[\s\n\r\t]+', '', str(text))


def longest_common_substring_len(s1, s2):
    """计算两个字符串的最长公共子串长度（动态规划，O(m*n)）

    用于判断两张聊天截图是否包含重叠内容。
    返回最长公共子串的字符数。
    """
    if not s1 or not s2:
        return 0
    m, n = len(s1), len(s2)
    dp = [0] * (n + 1)
    max_len = 0
    for i in range(1, m + 1):
        prev = 0
        for j in range(1, n + 1):
            temp = dp[j]
            if s1[i - 1] == s2[j - 1]:
                dp[j] = prev + 1
                if dp[j] > max_len:
                    max_len = dp[j]
            else:
                dp[j] = 0
            prev = temp
    return max_len
