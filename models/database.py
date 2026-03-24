"""数据库相关数据模型"""

import json
from typing import List, Dict, Any
from config.database import SCHEMA_FILE, BUSINESS_KNOWLEDGE_FILE, COMPETITION_QUESTIONS_FILE


class DatabaseSchema:
    """数据库表结构模型"""

    @staticmethod
    def load() -> List[Dict]:
        """加载数据库schema"""
        with open(SCHEMA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)


class BusinessKnowledge:
    """业务知识模型"""

    @staticmethod
    def load() -> str:
        """加载业务知识"""
        with open(BUSINESS_KNOWLEDGE_FILE, 'r', encoding='utf-8') as f:
            return f.read()


class CompetitionQuestions:
    """比赛题目模型"""

    @staticmethod
    def load() -> Dict:
        """加载比赛题目"""
        try:
            with open(COMPETITION_QUESTIONS_FILE, 'r', encoding='utf-8') as f:
                questions = json.load(f)
            return {q['sql_id']: q for q in questions}
        except Exception as e:
            print(f"无法加载比赛题目：{e}")
            return {}