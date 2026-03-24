"""
模式提取器 - 从SQL中提取可重用的模式
"""

import re
from typing import Dict, Any, List, Tuple
import sqlparse
from sqlparse.sql import Identifier, Comparison, Parenthesis
from sqlparse.tokens import Keyword, Name, String, Number


class PatternExtractor:
    """SQL模式提取器"""

    def extract_patterns(self, sql: str, question: str) -> Dict[str, Any]:
        """从SQL中提取模式"""
        try:
            parsed = sqlparse.parse(sql)[0]

            patterns = {
                'sql_template': self._extract_sql_template(sql),
                'tables_used': self._extract_tables(parsed),
                'columns_used': self._extract_columns(parsed),
                'join_type': self._extract_join_type(parsed),
                'aggregations': self._extract_aggregations(parsed),
                'filters': self._extract_filters(parsed),
                'group_by': self._extract_group_by(parsed),
                'order_by': self._extract_order_by(parsed),
                'question_type': self._classify_question_type(question)
            }

            return patterns
        except Exception as e:
            print(f"模式提取错误: {e}")
            return {}

    def _extract_sql_template(self, sql: str) -> str:
        """提取SQL模板（替换具体值为占位符）"""
        # 替换字符串常量
        template = re.sub(r"'[^']*'", "'{value}'", sql)
        # 替换数字常量
        template = re.sub(r'\b\d+\b', '{number}', template)
        # 替换日期
        template = re.sub(r'\b\d{4}\.\d{2}\.\d{2}\b', '{date}', template)
        template = re.sub(r'\b\d{8}\b', '{date}', template)

        return template

    def _extract_tables(self, parsed) -> List[str]:
        """提取使用的表"""
        tables = []
        in_from = False

        for token in parsed.tokens:
            if token.ttype is Keyword and token.value.upper() in ('FROM', 'JOIN'):
                in_from = True
                continue
            elif in_from and isinstance(token, Identifier):
                tables.append(token.get_real_name())
                in_from = False
            elif in_from and token.ttype is Name:
                tables.append(token.value)
                in_from = False

        return list(set(tables))

    def _extract_columns(self, parsed) -> List[str]:
        """提取使用的字段"""
        columns = []

        def _extract_from_token(token):
            if isinstance(token, Identifier):
                columns.append(token.get_real_name())
            elif token.ttype is Name:
                columns.append(token.value)

        for token in parsed.tokens:
            if token.ttype is Name:
                columns.append(token.value)
            elif isinstance(token, Identifier):
                _extract_from_token(token)

        return list(set(columns))

    def _extract_join_type(self, parsed) -> str:
        """提取JOIN类型"""
        sql_str = str(parsed).upper()

        if 'LEFT JOIN' in sql_str:
            return 'LEFT_JOIN'
        elif 'INNER JOIN' in sql_str:
            return 'INNER_JOIN'
        elif 'JOIN' in sql_str:
            return 'JOIN'
        else:
            return 'SINGLE_TABLE'

    def _extract_aggregations(self, parsed) -> List[str]:
        """提取聚合函数"""
        aggregations = []
        sql_str = str(parsed).upper()

        agg_functions = ['SUM', 'COUNT', 'AVG', 'MAX', 'MIN', 'GROUP_CONCAT']
        for agg in agg_functions:
            if agg in sql_str:
                aggregations.append(agg)

        return aggregations

    def _extract_filters(self, parsed) -> List[str]:
        """提取过滤条件"""
        filters = []

        for token in parsed.tokens:
            if isinstance(token, Comparison):
                filters.append(str(token))
            elif token.ttype is Keyword and token.value.upper() == 'WHERE':
                # 提取WHERE后面的条件
                pass

        return filters

    def _extract_group_by(self, parsed) -> List[str]:
        """提取GROUP BY字段"""
        group_by = []
        in_group_by = False

        for token in parsed.tokens:
            if token.ttype is Keyword and token.value.upper() == 'GROUP BY':
                in_group_by = True
                continue
            elif in_group_by:
                if token.ttype is Name:
                    group_by.append(token.value)
                elif isinstance(token, Identifier):
                    group_by.append(token.get_real_name())
                elif token.value == ',':
                    continue
                else:
                    break

        return group_by

    def _extract_order_by(self, parsed) -> List[Tuple[str, str]]:
        """提取ORDER BY字段和排序方式"""
        order_by = []
        in_order_by = False

        for token in parsed.tokens:
            if token.ttype is Keyword and token.value.upper() == 'ORDER BY':
                in_order_by = True
                continue
            elif in_order_by:
                if token.ttype is Name:
                    order_by.append((token.value, 'ASC'))
                elif isinstance(token, Identifier):
                    order_by.append((token.get_real_name(), 'ASC'))
                elif token.value.upper() in ('ASC', 'DESC'):
                    if order_by:
                        order_by[-1] = (order_by[-1][0], token.value.upper())

        return order_by

    def _classify_question_type(self, question: str) -> str:
        """分类问题类型"""
        question_lower = question.lower()

        if any(word in question_lower for word in ['统计', '总数', '数量', '多少']):
            return 'COUNT_QUERY'
        elif any(word in question_lower for word in ['求和', '总计', '总和']):
            return 'SUM_QUERY'
        elif any(word in question_lower for word in ['平均', '平均值']):
            return 'AVG_QUERY'
        elif any(word in question_lower for word in ['最大', '最高']):
            return 'MAX_QUERY'
        elif any(word in question_lower for word in ['最小', '最低']):
            return 'MIN_QUERY'
        elif any(word in question_lower for word in ['列表', '详情', '信息']):
            return 'DETAIL_QUERY'
        elif any(word in question_lower for word in ['排名', '排序']):
            return 'RANK_QUERY'
        else:
            return 'GENERAL_QUERY'

    def extract_business_patterns(self, question: str, sql: str) -> Dict[str, Any]:
        """提取业务逻辑模式"""
        patterns = {
            'time_range': self._extract_time_pattern(question, sql),
            'user_segment': self._extract_user_segment(question),
            'filters': self._extract_business_filters(question),
            'aggregations': self._extract_business_aggregations(question),
            'metrics': self._extract_metrics(question)
        }

        return patterns

    def _extract_time_pattern(self, question: str, sql: str) -> str:
        """提取时间范围模式"""
        question_lower = question.lower()
        sql_upper = sql.upper()

        if '天' in question_lower or 'DAYS' in sql_upper:
            return 'DAILY'
        elif '周' in question_lower or 'WEEK' in sql_upper:
            return 'WEEKLY'
        elif '月' in question_lower or 'MONTH' in sql_upper:
            return 'MONTHLY'
        elif '年' in question_lower or 'YEAR' in sql_upper:
            return 'YEARLY'
        elif '区间' in question_lower or 'BETWEEN' in sql_upper:
            return 'RANGE'
        else:
            return 'UNKNOWN'

    def _extract_user_segment(self, question: str) -> List[str]:
        """提取用户分群模式"""
        segments = []
        question_lower = question.lower()

        user_types = ['新用户', '老用户', '活跃用户', '付费用户', '流失用户', '回流用户']
        for user_type in user_types:
            if user_type in question_lower:
                segments.append(user_type)

        return segments

    def _extract_business_filters(self, question: str) -> List[str]:
        """提取业务过滤条件"""
        filters = []
        question_lower = question.lower()

        condition_keywords = ['标签为', '类型为', '状态为', '条件为', '包含', '不包含']
        for keyword in condition_keywords:
            if keyword in question_lower:
                filters.append(keyword)

        return filters

    def _extract_business_aggregations(self, question: str) -> List[str]:
        """提取业务聚合需求"""
        aggregations = []
        question_lower = question.lower()

        if '统计' in question_lower or '总数' in question_lower:
            aggregations.append('COUNT')
        if '求和' in question_lower or '总和' in question_lower:
            aggregations.append('SUM')
        if '平均' in question_lower:
            aggregations.append('AVG')
        if '最大' in question_lower or '最高' in question_lower:
            aggregations.append('MAX')
        if '最小' in question_lower or '最低' in question_lower:
            aggregations.append('MIN')

        return aggregations

    def _extract_metrics(self, question: str) -> List[str]:
        """提取业务指标"""
        metrics = []
        question_lower = question.lower()

        common_metrics = [
            '在线时长', '付费金额', '登录次数', '活跃度',
            '留存率', '转化率', 'ARPU', 'ARPPU'
        ]

        for metric in common_metrics:
            if metric in question_lower:
                metrics.append(metric)

        return metrics