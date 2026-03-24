import time
import pymysql
from decimal import Decimal
from typing import List, Dict, Any
from utils.sql_parser import extract_pure_sql
from utils.number_normalizer import normalize_numbers


class SQLExecutor:
    """SQL执行器（增强版，包含连接重试）"""

    def __init__(self, db_config: Dict):
        self.db_config = db_config

    def execute(self, sql_response: str, parse_sql: bool = True, optimize: bool = True) -> Dict[str, Any]:
        """执行SQL查询（包含连接重试和超时处理）

        Args:
            sql_response: 大模型响应或原始SQL
            parse_sql: 是否需要从响应中提取纯SQL（面向LLM输出）
            optimize: 是否自动优化（添加LIMIT等）
        """
        raw_sql = sql_response or ""
        pure_sql = extract_pure_sql(raw_sql) if parse_sql else raw_sql.strip()

        if not pure_sql:
            return {
                "status": "error",
                "error_message": "SQL 语句为空，无法执行",
                "sql_used": ""
            }

        print(f"执行SQL: {pure_sql[:100]}..." if len(pure_sql) > 100 else f"执行SQL: {pure_sql}")

        # 尝试优化SQL（减少数据量）
        optimized_sql = self._optimize_query(pure_sql) if optimize else pure_sql

        max_retries = 2
        for attempt in range(max_retries):
            conn = None
            try:
                # 增加连接超时和读取超时设置
                db_config_with_timeout = self.db_config.copy()
                db_config_with_timeout.update({
                    'connect_timeout': 30,
                    'read_timeout': 300,  # 5分钟
                    'write_timeout': 300
                })

                conn = pymysql.connect(**db_config_with_timeout)
                cursor = conn.cursor(pymysql.cursors.DictCursor)

                print(f"执行查询 (尝试 {attempt + 1}/{max_retries})...")
                cursor.execute(optimized_sql)
                query_result = cursor.fetchall()

                # 标准化数字
                query_result = normalize_numbers(query_result)

                return {
                    "status": "success",
                    "result": query_result,
                    "row_count": len(query_result),
                    "sql_used": optimized_sql
                }

            except pymysql.Error as e:
                error_code = e.args[0] if e.args else 0
                error_message = str(e)

                print(f"数据库错误 (尝试 {attempt + 1}/{max_retries}): {error_message}")

                # 如果是连接丢失错误，尝试重试
                if error_code == 2013 and attempt < max_retries - 1:  # Lost connection
                    print(f"连接丢失，等待 5 秒后重试...")
                    time.sleep(5)
                    continue
                else:
                    return {
                        "status": "error",
                        "error_message": f"数据库错误: {error_message}",
                        "sql_used": optimized_sql
                    }

            except Exception as e:
                return {
                    "status": "error",
                    "error_message": f"执行异常: {str(e)}",
                    "sql_used": optimized_sql
                }
            finally:
                if conn:
                    conn.close()

        return {
            "status": "error",
            "error_message": f"经过 {max_retries} 次尝试后仍然失败",
            "sql_used": optimized_sql
        }

    def _optimize_query(self, sql: str) -> str:
        """优化SQL查询以减少数据量"""
        # 检查是否可以使用LIMIT来测试查询
        if "GROUP BY" in sql.upper() and "LIMIT" not in sql.upper():
            # 在分组查询中添加LIMIT来减少返回数据量
            if sql.strip().endswith(';'):
                sql = sql[:-1] + " LIMIT 1000;"
            else:
                sql = sql + " LIMIT 1000"
            print("已自动添加LIMIT 1000 来优化查询性能")

        return sql

    def execute_raw(self, sql: str, optimize: bool = False) -> Dict[str, Any]:
        """直接执行原始SQL，不进行解析"""
        return self.execute(sql, parse_sql=False, optimize=optimize)

    def execute_with_limit(self, sql_response: str, limit: int = 100) -> Dict[str, Any]:
        """执行SQL查询并强制添加LIMIT"""
        pure_sql = extract_pure_sql(sql_response)

        # 确保SQL有LIMIT
        if "LIMIT" not in pure_sql.upper():
            if pure_sql.strip().endswith(';'):
                optimized_sql = pure_sql[:-1] + f" LIMIT {limit};"
            else:
                optimized_sql = pure_sql + f" LIMIT {limit}"
            print(f"强制添加LIMIT {limit}来测试查询")
        else:
            optimized_sql = pure_sql

        return self.execute(optimized_sql, parse_sql=False, optimize=False)