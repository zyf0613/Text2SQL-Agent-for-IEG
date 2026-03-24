"""SQL解析工具"""

import re
from typing import Optional


def extract_pure_sql(sql_response: str) -> str:
    """
    从模型响应中提取SQL语句（仅提取，不修改SQL内容）
    
    功能：
    1. 从代码块（```sql ... ```）中提取SQL
    2. 或从SQL关键字开始提取到分号结束
    3. 跳过明显的标记行（分隔线、emoji标记行）
    4. 绝对不修改SQL内容本身
    """
    if not sql_response or not sql_response.strip():
        return "SELECT 1;"

    original_response = sql_response
    
    # 方法1：尝试从代码块中提取（```sql ... ```）
    if "```sql" in original_response:
        match = re.search(r'```sql\s*(.*?)\s*```', original_response, re.DOTALL)
        if match:
            sql = match.group(1).strip()
            # 只移除行首的"sql"标记（如果有），不修改SQL内容
            if sql.lower().startswith('sql'):
                lines = sql.split('\n', 1)
                if len(lines) > 1:
                    sql = lines[1].strip()
            return sql
    
    # 方法2：尝试从普通代码块中提取（``` ... ```）
    if "```" in original_response:
        parts = original_response.split('```')
        if len(parts) >= 3:
            # 取中间部分（通常是代码）
            potential_sql = parts[1].strip()
            # 如果以"sql"开头，跳过第一行
            if potential_sql.lower().startswith('sql'):
                lines = potential_sql.split('\n', 1)
                if len(lines) > 1:
                    potential_sql = lines[1].strip()
            # 检查是否包含SQL关键字
            if any(keyword in potential_sql.upper() for keyword in ['SELECT', 'WITH', 'INSERT', 'UPDATE', 'DELETE', 'CREATE']):
                return potential_sql

    # 方法3：从SQL关键字开始提取，跳过标记行
    sql_keywords = ['SELECT', 'WITH', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP']
    lines = original_response.split('\n')
    sql_lines = []
    in_sql = False
    
    # 定义需要跳过的标记行（整行都是标记）
    skip_line_patterns = [
        r'^-+$',  # 分隔线（全为 - 的行）
        r'^=+$',  # 分隔线（全为 = 的行）
    ]
    
    for line in lines:
        line_stripped = line.strip()
        
        # 跳过空行
        if not line_stripped:
            continue
        
        # 跳过明显的标记行（整行都是标记）
        is_marker_line = False
        for pattern in skip_line_patterns:
            if re.match(pattern, line_stripped):
                is_marker_line = True
                break
        
        if is_marker_line:
            if in_sql:
                # 如果已经在SQL中，遇到标记行可能表示SQL结束
                break
            continue
        
        # 检测SQL开始（以SQL关键字开头）
        if not in_sql:
            if any(line_stripped.upper().startswith(keyword) for keyword in sql_keywords):
                in_sql = True
            else:
                # 如果还没开始SQL，跳过这行
                continue
        
        # 如果已经在SQL中，收集SQL行（使用原始行，保持格式）
        if in_sql:
            sql_lines.append(line)
            # 如果行以分号结尾，可能是SQL结束
            if line_stripped.endswith(';'):
                # 检查下一行是否还是SQL（可能是多行SQL）
                # 这里不立即break，继续收集直到遇到明显的标记行
                pass

    # 如果找到了SQL行，返回它们（保持原始格式）
    if sql_lines:
        # 合并SQL行，保持原始格式
        pure_sql = '\n'.join(sql_lines).strip()
        return pure_sql

    # 如果以上方法都失败，返回原始响应（不做任何修改）
    return original_response.strip()


def parse_table_aliases(sql: str) -> dict[str, str]:
    """解析SQL中的表别名"""
    table_pattern = r'\b(?:FROM|JOIN)\s+(\w+)(?:\s+(?:AS\s+)?(\w+))?'
    table_matches = re.findall(table_pattern, sql, re.IGNORECASE)

    aliases = {}
    for table_match in table_matches:
        table_name = table_match[0]
        alias = table_match[1] if table_match[1] else table_name
        aliases[alias] = table_name

    return aliases