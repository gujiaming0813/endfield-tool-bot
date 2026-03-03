# -*- coding: utf-8 -*-
"""
内容安全过滤服务

基于 DFA（确定有限状态自动机）算法实现高效的敏感词检测
"""
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.utils.logger import get_logger

logger = get_logger(__name__)


class ContentFilterService:
    """
    内容安全过滤服务

    功能：
    - 基于 DFA 算法的敏感词检测
    - 支持从文件加载敏感词库
    - 支持动态添加/删除敏感词
    - 提供检测和过滤两种模式
    """

    # 敏感词检测的默认回复
    USER_INPUT_BLOCKED_REPLY = "管理员要注意自己的言行哦～"
    BOT_OUTPUT_BLOCKED_REPLY = "抱歉，我暂时无法回答这个问题，请换种方式提问～"

    def __init__(self) -> None:
        """初始化内容过滤器"""
        # DFA 字典树
        self._word_tree: Dict = {}
        # 敏感词集合（用于快速判断）
        self._sensitive_words: Set[str] = set()
        # 特殊字符正则（用于预处理）
        self._special_char_pattern = re.compile(
            r"[^\u4e00-\u9fa5a-zA-Z0-9]"  # 非中文、英文、数字
        )
        # 干扰字符映射（用于绕过检测的字符替换）
        self._confusing_chars = {
            "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
            "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
            "ａ": "a", "ｂ": "b", "ｃ": "c", "ｄ": "d", "ｅ": "e",
            "ｆ": "f", "ｇ": "g", "ｈ": "h", "ｉ": "i", "ｊ": "j",
            "ｋ": "k", "ｌ": "l", "ｍ": "m", "ｎ": "n", "ｏ": "o",
            "ｐ": "p", "ｑ": "q", "ｒ": "r", "ｓ": "s", "ｔ": "t",
            "ｕ": "u", "ｖ": "v", "ｗ": "w", "ｘ": "x", "ｙ": "y",
            "ｚ": "z",
            "Ａ": "A", "Ｂ": "B", "Ｃ": "C", "Ｄ": "D", "Ｅ": "E",
            "Ｆ": "F", "Ｇ": "G", "Ｈ": "H", "Ｉ": "I", "Ｊ": "J",
            "Ｋ": "K", "Ｌ": "L", "Ｍ": "M", "Ｎ": "N", "Ｏ": "O",
            "Ｐ": "P", "Ｑ": "Q", "Ｒ": "R", "Ｓ": "S", "Ｔ": "T",
            "Ｕ": "U", "Ｖ": "V", "Ｗ": "W", "Ｘ": "X", "Ｙ": "Y",
            "Ｚ": "Z",
        }

    def add_word(self, word: str) -> None:
        """
        添加单个敏感词

        Args:
            word: 敏感词
        """
        word = word.strip()
        if not word or word in self._sensitive_words:
            return

        self._sensitive_words.add(word)

        # 构建字典树
        node = self._word_tree
        for char in word:
            if char not in node:
                node[char] = {}
            node = node[char]
        # 标记词尾
        node["__is_end__"] = True

    def add_words(self, words: List[str]) -> None:
        """
        批量添加敏感词

        Args:
            words: 敏感词列表
        """
        for word in words:
            self.add_word(word)

    def remove_word(self, word: str) -> bool:
        """
        移除敏感词

        注意：DFA 树的删除比较复杂，这里简单实现为标记删除

        Args:
            word: 要移除的敏感词

        Returns:
            是否成功移除
        """
        word = word.strip()
        if word not in self._sensitive_words:
            return False

        self._sensitive_words.discard(word)

        # 重建字典树（简化实现）
        self._rebuild_tree()
        return True

    def _rebuild_tree(self) -> None:
        """重建字典树"""
        self._word_tree = {}
        words = list(self._sensitive_words)
        self._sensitive_words.clear()
        self.add_words(words)

    def load_from_file(self, file_path: Path, encoding: str = "utf-8") -> int:
        """
        从文件加载敏感词库

        文件格式：每行一个敏感词，支持 # 开头的注释行

        Args:
            file_path: 词库文件路径
            encoding: 文件编码

        Returns:
            加载的敏感词数量
        """
        if not file_path.exists():
            logger.warning(f"敏感词库文件不存在: {file_path}")
            return 0

        count = 0
        try:
            with open(file_path, "r", encoding=encoding) as f:
                for line in f:
                    line = line.strip()
                    # 跳过空行和注释
                    if not line or line.startswith("#"):
                        continue
                    self.add_word(line)
                    count += 1

            logger.info(f"从文件加载敏感词: {file_path}，共 {count} 个")
        except Exception as e:
            logger.exception(f"加载敏感词库失败: {e}")

        return count

    def _normalize_text(self, text: str) -> str:
        """
        文本标准化

        处理全角字符、特殊字符等干扰

        Args:
            text: 原始文本

        Returns:
            标准化后的文本
        """
        # 转换全角字符
        result = []
        for char in text:
            result.append(self._confusing_chars.get(char, char))
        return "".join(result)

    def detect(self, text: str) -> Tuple[bool, List[str]]:
        """
        检测文本中是否包含敏感词

        Args:
            text: 待检测文本

        Returns:
            (是否包含敏感词, 检测到的敏感词列表)
        """
        if not text:
            return False, []

        # 文本标准化
        normalized_text = self._normalize_text(text)
        detected_words = set()

        # DFA 匹配
        for i in range(len(normalized_text)):
            node = self._word_tree
            j = i
            word_chars = []

            while j < len(normalized_text):
                char = normalized_text[j]
                if char in node:
                    word_chars.append(char)
                    node = node[char]
                    if node.get("__is_end__"):
                        # 找到敏感词
                        detected_words.add("".join(word_chars))
                    j += 1
                else:
                    break

        is_sensitive = len(detected_words) > 0

        if is_sensitive:
            logger.warning(
                f"检测到敏感词: {detected_words}",
                extra={"text_preview": text[:50]},
            )

        return is_sensitive, list(detected_words)

    def filter_text(
        self, text: str, replacement: str = "*"
    ) -> Tuple[str, List[str]]:
        """
        过滤敏感词（替换为指定字符）

        Args:
            text: 待过滤文本
            replacement: 替换字符

        Returns:
            (过滤后的文本, 被替换的敏感词列表)
        """
        if not text:
            return text, []

        normalized_text = self._normalize_text(text)
        replaced_words = []
        result = list(text)
        text_len = len(text)

        # DFA 匹配并记录位置
        i = 0
        while i < text_len:
            node = self._word_tree
            j = i
            match_end = -1
            match_word = None

            while j < text_len:
                char = normalized_text[j]
                if char in node:
                    node = node[char]
                    if node.get("__is_end__"):
                        match_end = j
                        match_word = text[i : j + 1]
                    j += 1
                else:
                    break

            if match_word:
                # 替换敏感词
                for k in range(i, match_end + 1):
                    if k < text_len:
                        result[k] = replacement
                replaced_words.append(match_word)
                i = match_end + 1
            else:
                i += 1

        return "".join(result), replaced_words

    def check_user_input(self, text: str) -> Tuple[bool, str, List[str]]:
        """
        检查用户输入

        Args:
            text: 用户输入文本

        Returns:
            (是否通过, 回复消息, 检测到的敏感词列表)
        """
        is_sensitive, words = self.detect(text)
        if is_sensitive:
            return False, self.USER_INPUT_BLOCKED_REPLY, words
        return True, "", []

    def check_bot_output(self, text: str) -> Tuple[bool, str, List[str]]:
        """
        检查机器人输出

        Args:
            text: 机器人输出文本

        Returns:
            (是否通过, 回复给用户的消息, 检测到的敏感词列表)
        """
        is_sensitive, words = self.detect(text)
        if is_sensitive:
            return False, self.BOT_OUTPUT_BLOCKED_REPLY, words
        return True, "", []

    @property
    def word_count(self) -> int:
        """获取当前敏感词数量"""
        return len(self._sensitive_words)

    def get_all_words(self) -> List[str]:
        """获取所有敏感词"""
        return list(self._sensitive_words)

    def clear(self) -> None:
        """清空敏感词库"""
        self._word_tree = {}
        self._sensitive_words.clear()
        logger.info("敏感词库已清空")


# 全局单例
_content_filter: Optional[ContentFilterService] = None


def get_content_filter() -> ContentFilterService:
    """
    获取内容过滤器实例（单例）

    Returns:
        ContentFilterService 实例
    """
    global _content_filter
    if _content_filter is None:
        _content_filter = ContentFilterService()
    return _content_filter
