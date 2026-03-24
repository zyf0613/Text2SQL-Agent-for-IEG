"""表结构验证器"""

import re
from typing import List, Dict, Any, Optional, Tuple


class TableStructureValidator:
    """表结构验证器"""

    def __init__(self, schema: List[Dict]):
        self.schema = schema
        self.table_info = self._build_table_info()

    def _build_table_info(self) -> Dict:
        """构建表结构信息索引"""
        table_info = {}
        for table in self.schema:
            table_name = table.get('table_name')
            if table_name:
                table_info[table_name] = {
                    'columns': set(),
                    'column_details': {},
                    'table_description': table.get('table_description', '')
                }
                for col in table.get('columns', []):
                    col_name = col.get('col') or col.get('name')
                    if col_name:
                        table_info[table_name]['columns'].add(col_name)
                        table_info[table_name]['column_details'][col_name] = {
                            'type': col.get('type', 'unknown'),
                            'description': col.get('description', col.get('comment', ''))
                        }
        return table_info

    def validate_field_ownership(self, sql: str, table_list: List[str]) -> Tuple[bool, List[str]]:
        """验证字段归属是否正确"""
        errors = []

        # 字段归属规则
        field_ownership = {
            'dws_mgamejp_login_user_activity_di': ['suserid', 'sgamecode', 'ionlinetime', 'dtstatdate', 'saccounttype',
                                                   'suseridtype', 'splattype', 'splat'],
            'dim_vplayerid_vies_df': ['vplayerid', 'dtstatdate', 'itag']
        }

        # 检查字段使用
        column_pattern = r'\b(\w+)\.(\w+)\b'
        column_matches = re.findall(column_pattern, sql, re.IGNORECASE)

        for alias, column in column_matches:
            # 确定实际表名
            actual_table = None
            for table_name in table_list:
                if alias.lower() in [table_name.lower(), 'a', 'b']:
                    actual_table = table_name
                    break

            if actual_table and actual_table in field_ownership:
                if column not in field_ownership[actual_table]:
                    # 检查字段是否在另一个表中
                    other_tables = [t for t in table_list if t != actual_table]
                    for other_table in other_tables:
                        if other_table in field_ownership and column in field_ownership[other_table]:
                            errors.append(f"字段 '{column}' 属于表 '{other_table}'，不是 '{actual_table}'")
                            break

        return len(errors) == 0, errors

    def get_table_suggestions(self, table_name: str) -> List[str]:
        """获取表名建议（用于纠错）"""
        suggestions = []
        table_name_lower = table_name.lower()

        for known_table in self.table_info.keys():
            if table_name_lower in known_table.lower():
                suggestions.append(known_table)

        return suggestions

    def get_column_suggestions(self, table_name: str, column_name: str) -> List[str]:
        """获取字段名建议（用于纠错）"""
        if table_name not in self.table_info:
            return []

        suggestions = []
        column_name_lower = column_name.lower()

        for known_column in self.table_info[table_name]['columns']:
            if column_name_lower in known_column.lower():
                suggestions.append(known_column)

        return suggestions

    def validate_sql_against_question(self, sql: str, question_tables: List[str]) -> Tuple[bool, List[str]]:
        """验证SQL是否使用了问题指定的表"""
        errors = []

        # 提取SQL中使用的表
        used_tables = self._extract_used_tables(sql)

        # 检查是否使用了问题指定之外的表
        extra_tables = [table for table in used_tables if table not in question_tables]
        if extra_tables:
            errors.append(f"SQL中使用了问题未指定的表: {extra_tables}")

        # 检查是否缺少问题指定的表
        missing_tables = [table for table in question_tables if table not in used_tables]
        if missing_tables:
            errors.append(f"SQL中缺少问题指定的表: {missing_tables}")

        return len(errors) == 0, errors

    def _extract_used_tables(self, sql: str) -> List[str]:
        """提取SQL中使用的所有表"""
        tables = []

        # 查找FROM和JOIN后面的表名
        from_matches = re.findall(r'\bFROM\s+(\w+)', sql, re.IGNORECASE)
        join_matches = re.findall(r'\bJOIN\s+(\w+)', sql, re.IGNORECASE)

        tables.extend(from_matches)
        tables.extend(join_matches)

        return list(set(tables))