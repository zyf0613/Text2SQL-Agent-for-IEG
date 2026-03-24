"""
智能笔记本 - 从golden_sql中学习并构建可重用知识
"""

import json
import re
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
from learning.pattern_extractor import PatternExtractor
from learning.knowledge_base import KnowledgeBase
from learning.similarity_matcher import SimilarityMatcher


class SmartNotebook:
    """智能笔记本 - 学习golden_sql并构建知识库"""

    def __init__(self, golden_sql_path: str = 'data/golden_sql.json'):
        self.golden_sql_path = Path(golden_sql_path)
        self.pattern_extractor = PatternExtractor()
        self.knowledge_base = KnowledgeBase()
        self.similarity_matcher = SimilarityMatcher()

        # 加载和学习golden_sql
        self.golden_examples = self._load_golden_sql()
        if self.golden_examples:
            self._learn_from_golden_sql()

    def _load_golden_sql(self) -> List[Dict[str, Any]]:
        """加载golden_sql数据"""
        try:
            with open(self.golden_sql_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                print(f"加载了 {len(data)} 条 golden_sql 示例")
                return data
        except Exception as e:
            print(f"无法加载 golden_sql: {e}")
            return []

    def _learn_from_golden_sql(self):
        """从golden_sql中学习模式"""
        print("正在从golden_sql中学习模式...")

        for example in self.golden_examples:
            question = example.get('question', '')
            sql = example.get('sql', '')

            if question and sql:
                # 提取SQL模式
                patterns = self.pattern_extractor.extract_patterns(sql, question)

                # 学习业务逻辑模式
                business_patterns = self.pattern_extractor.extract_business_patterns(question, sql)

                # 添加到知识库
                self.knowledge_base.add_knowledge(
                    question=question,
                    sql=sql,
                    patterns=patterns,
                    business_patterns=business_patterns
                )

        print(f"学习完成！知识库中有 {len(self.knowledge_base.knowledge_items)} 个知识项")

    def find_similar_solutions(self, new_question: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """为新问题寻找相似的解决方案"""
        return self.similarity_matcher.find_similar(
            new_question,
            self.knowledge_base.knowledge_items,
            top_k=top_k
        )

    def generate_learning_advice(self, new_question: str, table_list: List[str] = None) -> str:
        """为新问题生成学习建议（改进版）"""
        similar_solutions = self.find_similar_solutions(new_question, top_k=2)

        if not similar_solutions:
            return "智能笔记本建议\n\n暂时没有找到相关的学习示例。请仔细检查表名和字段名是否正确。"

        advice = "智能笔记本建议\n\n"
        advice += "基于以往的成功案例，建议参考以下模式：\n\n"

        for i, solution in enumerate(similar_solutions, 1):
            advice += f"### 参考示例 {i}:\n"
            advice += f"**原问题**: {solution['question'][:100]}...\n"

            # 显示使用的表
            tables_used = solution['patterns'].get('tables_used', [])
            if tables_used:
                advice += f"**使用的表**: {', '.join(tables_used)}\n"

            # 显示SQL模板（简化）
            sql_template = solution['patterns'].get('sql_template', '')
            if len(sql_template) > 100:
                sql_template = sql_template[:100] + "..."
            advice += f"**SQL模式**: {sql_template}\n"

            # 提取关键业务模式
            biz_patterns = solution.get('business_patterns', {})
            if biz_patterns.get('filters'):
                advice += f"**常用过滤条件**: {', '.join(biz_patterns['filters'][:2])}\n"

            if biz_patterns.get('aggregations'):
                advice += f"**常用聚合**: {', '.join(biz_patterns['aggregations'][:2])}\n"

            advice += f"**问题类型**: {solution['patterns'].get('question_type', '未知')}\n"
            advice += "\n"

        advice += "重要提醒:\n"
        advice += "- 不要直接复制 SQL，理解其模式后进行调整\n"
        advice += "- 必须使用当前问题指定的表和字段名\n"
        advice += "- 仔细检查日期范围和其他条件是否匹配\n"
        advice += "- 确保 JOIN 条件使用正确的字段\n"
        
        # 添加针对当前问题的特定提醒
        if table_list:
            advice += f"\n当前问题涉及的表：{', '.join(table_list)}\n"
            advice += "请确保只使用这些表，不要使用其他表！\n"

        return advice

    def add_new_knowledge(self, question: str, sql: str, is_correct: bool = True):
        """添加新的知识到笔记本"""
        if is_correct:
            patterns = self.pattern_extractor.extract_patterns(sql, question)
            business_patterns = self.pattern_extractor.extract_business_patterns(question, sql)

            self.knowledge_base.add_knowledge(
                question=question,
                sql=sql,
                patterns=patterns,
                business_patterns=business_patterns
            )
            print("新知识已添加到笔记本")

    def show_knowledge_summary(self):
        """显示知识库摘要"""
        return self.knowledge_base.get_summary()

    def save_knowledge_base(self):
        """保存知识库到文件"""
        self.knowledge_base.save_to_file()

    def load_knowledge_base(self):
        """从文件加载知识库"""
        self.knowledge_base.load_from_file()