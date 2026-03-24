"""会话相关数据模型"""

from typing import List, Dict, Any
from datetime import datetime


class Conversation:
    """会话模型"""

    def __init__(self):
        self.messages: List[Dict[str, Any]] = []
        self.created_at = datetime.now()

    def add_message(self, role: str, content: str):
        """添加消息"""
        self.messages.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now()
        })

    def get_history(self) -> List[Dict[str, Any]]:
        """获取会话历史"""
        return self.messages

    def clear(self):
        """清空会话"""
        self.messages = []