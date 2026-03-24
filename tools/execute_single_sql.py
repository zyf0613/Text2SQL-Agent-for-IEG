#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
直接执行单个SQL语句的工具脚本

使用方法:
    python tools/execute_single_sql.py
    
脚本会先询问题号，然后输入SQL，执行后自动保存到对应题号的调试结果文件中。
"""

import sys
import json
from pathlib import Path
from typing import Dict, Any
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from config.database import DB_CONFIG
from tools.sql_exe import execute_sql_with_pymysql, DecimalEncoder
import pymysql


def execute_single_sql(sql: str, db_config: Dict = None) -> Dict[str, Any]:
    """
    执行单个SQL语句并返回结果
    
    Args:
        sql: 要执行的SQL语句
        db_config: 数据库配置，如果为None则使用默认配置
        
    Returns:
        包含status、result或error_message的字典
    """
    if db_config is None:
        db_config = DB_CONFIG
    
    conn = None
    sql_executor = execute_sql_with_pymysql()
    
    try:
        # 连接数据库
        print(f"正在连接数据库：{db_config.get('host')}:{db_config.get('port')}/{db_config.get('db')}")
        conn = pymysql.connect(**db_config)
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        
        # 执行SQL
        print(f"正在执行SQL...")
        print(f"SQL: {sql[:200]}{'...' if len(sql) > 200 else ''}")
        cursor.execute(sql)
        query_result = cursor.fetchall()
        
        # 使用sql_exe.py中的函数处理结果
        normalized_result = sql_executor.normalize_numbers_in_result(query_result)
        
        # 返回成功结果
        print(f"SQL执行成功，返回 {len(normalized_result)} 条记录")
        return {
            "status": "success",
            "result": normalized_result,
            "row_count": len(normalized_result)
        }
        
    except pymysql.Error as e:
        # 报错直接记录，不重试
        error_message = str(e)
        print(f"SQL执行出错：{error_message}")
        return {
            "status": "error",
            "result": [],
            "error_message": error_message
        }
    except Exception as e:
        # 处理其他异常
        error_message = str(e)
        print(f"执行SQL时发生异常：{error_message}")
        return {
            "status": "error",
            "result": [],
            "error_message": error_message
        }
    finally:
        if conn:
            conn.close()
            print("数据库连接已关闭")


def print_result(result: Dict[str, Any], output_format: str = "table"):
    """
    打印执行结果
    
    Args:
        result: 执行结果字典
        output_format: 输出格式，可选 "table"（表格）或 "json"（JSON格式）
    """
    if result["status"] == "error":
        print(f"\n执行失败:")
        print(f"错误信息：{result.get('error_message', '未知错误')}")
        return
        
    rows = result.get("result", [])
    if not rows:
        print("\n执行成功，但未返回任何数据")
        return
        
    if output_format == "json":
        # JSON格式输出
        print("\n执行结果 (JSON格式):")
        print(json.dumps(rows, ensure_ascii=False, indent=2, cls=DecimalEncoder))
    else:
        # 表格格式输出
        print(f"\n执行结果 (共 {len(rows)} 条记录):")
        print("=" * 80)
        
        # 获取所有列名
        if rows:
            columns = list(rows[0].keys())
            
            # 打印表头
            header = " | ".join([f"{col:20}" for col in columns])
            print(header)
            print("-" * 80)
            
            # 打印数据（限制显示前50行）
            max_rows = 50
            for i, row in enumerate(rows[:max_rows]):
                values = [str(row.get(col, ""))[:20] for col in columns]
                row_str = " | ".join([f"{val:20}" for val in values])
                print(row_str)
            
            if len(rows) > max_rows:
                print(f"... (还有 {len(rows) - max_rows} 行数据未显示)")
        
        print("=" * 80)


def normalize_sql_id(sql_id: str) -> str:
    """将用户输入的ID标准化为sql_id格式"""
    sql_id = sql_id.strip()
    # 如果是纯数字，自动添加 sql_ 前缀
    if sql_id.isdigit():
        return f"sql_{sql_id}"
    # 如果已经是 sql_ 格式，直接返回
    elif sql_id.startswith('sql_'):
        return sql_id
    # 否则尝试添加 sql_ 前缀
    else:
        return f"sql_{sql_id}" if not sql_id.startswith('sql_') else sql_id


def save_to_debug_result(sql_id: str, sql: str, execution_result: Dict[str, Any]):
    """
    将SQL和执行结果保存到对应题号的调试结果文件中
    
    Args:
        sql_id: 题目ID
        sql: SQL语句
        execution_result: 执行结果字典
    """
    debug_output_dir = project_root / "debug_results"
    debug_output_dir.mkdir(exist_ok=True)
    
    debug_file = debug_output_dir / f"{sql_id}_debug.json"
    
    # 如果文件已存在，尝试加载现有数据
    debug_record = {}
    if debug_file.exists():
        try:
            with open(debug_file, 'r', encoding='utf-8') as f:
                debug_record = json.load(f)
        except Exception as e:
            print(f"警告：无法读取现有调试文件，将创建新文件：{e}")
    
    # 更新或创建调试记录
    debug_record["sql_id"] = sql_id
    debug_record["final_sql"] = sql
    debug_record["final_result"] = execution_result
    debug_record["execution_time"] = datetime.now().isoformat()
    
    # 如果之前没有start_time，添加一个
    if "start_time" not in debug_record:
        debug_record["start_time"] = datetime.now().isoformat()
    
    # 保存文件
    with open(debug_file, 'w', encoding='utf-8') as f:
        json.dump(debug_record, f, ensure_ascii=False, indent=2, cls=DecimalEncoder)
    
    print(f"结果已保存到：{debug_file.absolute()}")


def main():
    """主函数"""
    print("=" * 80)
    print("SQL执行工具")
    print("=" * 80)
    
    # 1. 询问题号
    try:
        sql_id_input = input("\n请输入题号（如: 1 或 sql_1）: ").strip()
        if not sql_id_input:
            print("错误：未提供题号")
            sys.exit(1)
        
        sql_id = normalize_sql_id(sql_id_input)
        print(f"题号：{sql_id}")
    except (KeyboardInterrupt, EOFError):
        print("\n👋 已取消")
        sys.exit(0)
    
    # 2. 输入SQL
    print("\n请输入要执行的SQL语句（可以多行，以分号结尾）:")
    print("提示: 输入完成后按回车，然后按 Ctrl+D (Linux/Mac) 或 Ctrl+Z (Windows) 结束输入")
    
    lines = []
    try:
        while True:
            line = input()
            lines.append(line)
    except EOFError:
        pass
    
    sql = "\n".join(lines).strip()
    
    if not sql:
        print("错误：未提供SQL语句")
        sys.exit(1)
    
    # 移除末尾的分号（如果有）
    sql = sql.rstrip(';').strip()
    
    # 3. 执行SQL
    execution_result = execute_single_sql(sql)
    
    # 4. 打印结果
    print_result(execution_result, output_format="table")
    
    # 5. 自动保存到调试结果文件
    save_to_debug_result(sql_id, sql, execution_result)


if __name__ == "__main__":
    main()

