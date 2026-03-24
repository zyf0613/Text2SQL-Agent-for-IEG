"""
知识库管理 - 存储和管理学习到的知识
"""

import json
import pickle
from typing import List, Dict, Any
from pathlib import Path
from datetime import datetime


class KnowledgeBase:
    """知识库管理器"""

    def __init__(self, knowledge_file: str = 'data/learned_knowledge.json'):
        self.knowledge_file = Path(knowledge_file)
        self.knowledge_items: List[Dict[str, Any]] = []
        self.load_from_file()

    def add_knowledge(self, question: str, sql: str, patterns: Dict, business_patterns: Dict):
        """添加知识项"""
        knowledge_item = {
            'id': len(self.knowledge_items) + 1,
            'question': question,
            'sql': sql,
            'patterns': patterns,
            'business_patterns': business_patterns,
            'learned_at': datetime.now().isoformat(),
            'usage_count': 0
        }

        # 检查是否已存在类似知识
        if not self._is_duplicate(question, sql):
            self.knowledge_items.append(knowledge_item)

    def _is_duplicate(self, question: str, sql: str) -> bool:
        """检查是否重复知识"""
        for item in self.knowledge_items:
            # 兼容新旧格式：检查item是否是字典且包含所需字段
            if not isinstance(item, dict):
                continue
            
            # 旧格式：包含 question 和 sql 字段
            if 'question' in item and 'sql' in item:
                if (item['question'] == question or
                        item['sql'] == sql or
                        (item.get('patterns') and isinstance(item['patterns'], dict) and
                         item['patterns'].get('sql_template') == sql)):
                    return True
        
        return False

    def find_by_question_type(self, question_type: str) -> List[Dict[str, Any]]:
        """根据问题类型查找知识"""
        result = []
        for item in self.knowledge_items:
            if not isinstance(item, dict) or 'patterns' not in item:
                continue
            patterns = item.get('patterns', {})
            if isinstance(patterns, dict) and patterns.get('question_type') == question_type:
                result.append(item)
        return result

    def find_by_tables(self, tables: List[str]) -> List[Dict[str, Any]]:
        """根据表名查找知识"""
        result = []
        for item in self.knowledge_items:
            if not isinstance(item, dict) or 'patterns' not in item:
                continue
            patterns = item.get('patterns', {})
            if isinstance(patterns, dict):
                item_tables = patterns.get('tables_used', [])
                if any(table in item_tables for table in tables):
                    result.append(item)
        return result

    def increment_usage(self, knowledge_id: int):
        """增加知识使用次数"""
        for item in self.knowledge_items:
            if item['id'] == knowledge_id:
                item['usage_count'] += 1
                break

    def get_most_used(self, top_n: int = 5) -> List[Dict[str, Any]]:
        """获取最常用的知识"""
        sorted_items = sorted(self.knowledge_items,
                              key=lambda x: x.get('usage_count', 0),
                              reverse=True)
        return sorted_items[:top_n]

    def get_summary(self) -> Dict[str, Any]:
        """获取知识库摘要"""
        question_types = {}
        table_usage = {}
        aggregation_usage = {}

        for item in self.knowledge_items:
            # 跳过非字典类型或新格式的业务知识
            if not isinstance(item, dict) or 'patterns' not in item:
                continue
            
            patterns = item.get('patterns', {})
            if not isinstance(patterns, dict):
                continue
            
            # 统计问题类型
            q_type = patterns.get('question_type', 'UNKNOWN')
            question_types[q_type] = question_types.get(q_type, 0) + 1

            # 统计表使用情况
            for table in patterns.get('tables_used', []):
                table_usage[table] = table_usage.get(table, 0) + 1

            # 统计聚合函数使用情况
            for agg in patterns.get('aggregations', []):
                aggregation_usage[agg] = aggregation_usage.get(agg, 0) + 1

        return {
            'total_knowledge_items': len([item for item in self.knowledge_items 
                                         if isinstance(item, dict) and 'question' in item]),
            'question_types': question_types,
            'table_usage': table_usage,
            'aggregation_usage': aggregation_usage,
            'most_used_tables': sorted(table_usage.items(), key=lambda x: x[1], reverse=True)[:5],
            'most_common_question_types': sorted(question_types.items(), key=lambda x: x[1], reverse=True)[:5]
        }

    def save_to_file(self):
        """保存知识库到文件"""
        try:
            self.knowledge_file.parent.mkdir(exist_ok=True)
            with open(self.knowledge_file, 'w', encoding='utf-8') as f:
                json.dump(self.knowledge_items, f, ensure_ascii=False, indent=2)
            print(f"知识库已保存到 {self.knowledge_file}")
        except Exception as e:
            print(f"保存知识库失败：{e}")

    def load_from_file(self):
        """从文件加载知识库"""
        try:
            if self.knowledge_file.exists():
                with open(self.knowledge_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # 兼容新旧两种格式
                if isinstance(data, list):
                    # 检查是新格式（分类知识）还是旧格式（question-sql对）
                    if data and isinstance(data[0], dict):
                        # 检查是否是新格式（包含"分类名称"字段）
                        if '分类名称' in data[0] or '内容' in data[0]:
                            # 新格式：业务知识文档，不转换为知识项
                            # 这些知识会在其他地方使用，这里只存储旧格式的知识项
                            self.knowledge_items = []
                            print(f"从 {self.knowledge_file} 加载了业务知识文档（{len(data)} 个分类）")
                        else:
                            # 旧格式：question-sql 对
                            self.knowledge_items = data
                            print(f"从 {self.knowledge_file} 加载了 {len(self.knowledge_items)} 个知识项")
                    else:
                        self.knowledge_items = []
                else:
                    self.knowledge_items = []
        except Exception as e:
            print(f"加载知识库失败：{e}")
            self.knowledge_items = []

    def clear(self):
        """清空知识库"""
        self.knowledge_items = []
        print("🗑️ 知识库已清空")