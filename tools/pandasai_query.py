"""
PandasAI 自然语言数据库查询工具
通过自然语言与数据库交互，获取数据分析结果
"""

import sys
import pandas as pd
import pymysql
from typing import Optional, List, Dict, Any
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from config.database import DB_CONFIG
from config.api_keys import GPT5_API_KEY, GPT5_BASE_URL

try:
    from pandasai import SmartDataframe
    from pandasai.llm.openai import OpenAI
except ImportError:
    print("请先安装 PandasAI:")
    print("   pip install pandasai")
    sys.exit(1)


class PandasAIDatabaseQuery:
    """使用 PandasAI 进行自然语言数据库查询"""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        """
        初始化 PandasAI 查询工具
        
        Args:
            api_key: OpenAI 兼容 API 密钥（默认使用 GPT5_API_KEY）
            base_url: API 基础 URL（默认使用 GPT5_BASE_URL）
        """
        self.db_config = DB_CONFIG
        
        # 初始化 LLM（使用 GPT-5.1 或 OpenAI 兼容 API）
        api_key = api_key or GPT5_API_KEY
        base_url = base_url or GPT5_BASE_URL
        
        try:
            # 尝试使用自定义 base_url（如 GPT-5.1）
            if base_url and base_url != "https://api.openai.com/v1":
                # 使用 OpenAI 兼容接口
                self.llm = OpenAI(
                    api_token=api_key,
                    base_url=base_url
                )
            else:
                self.llm = OpenAI(api_token=api_key)
            
            print("PandasAI LLM 初始化成功")
        except Exception as e:
            print(f"LLM 初始化失败：{e}")
            print("   提示: 请检查 API 密钥配置")
            sys.exit(1)
        
        self.df: Optional[pd.DataFrame] = None
        self.smart_df: Optional[SmartDataframe] = None

    def load_data_from_sql(self, sql: str, limit: Optional[int] = None) -> pd.DataFrame:
        """
        从数据库执行 SQL 查询并加载到 DataFrame
        
        Args:
            sql: SQL 查询语句
            limit: 可选，限制返回行数（用于大数据集）
            
        Returns:
            pandas DataFrame
        """
        if limit:
            # 如果 SQL 中没有 LIMIT，添加一个
            sql_upper = sql.upper()
            if "LIMIT" not in sql_upper:
                if sql.strip().endswith(';'):
                    sql = sql[:-1] + f" LIMIT {limit};"
                else:
                    sql = sql + f" LIMIT {limit}"
            print(f"已自动添加 LIMIT {limit} 限制数据量")
                
        print(f"执行SQL 查询...")
        print(f"   {sql[:200]}..." if len(sql) > 200 else f"   {sql}")
        
        conn = None
        try:
            conn = pymysql.connect(**self.db_config)
            df = pd.read_sql(sql, conn)
            print(f"成功加载 {len(df)} 行数据，{len(df.columns)} 列")
            return df
        except Exception as e:
            print(f"数据库查询失败：{e}")
            raise
        finally:
            if conn:
                conn.close()

    def load_data_from_table(self, table_name: str, limit: int = 10000) -> pd.DataFrame:
        """
        从指定表加载数据
        
        Args:
            table_name: 表名
            limit: 限制行数（默认 10000）
            
        Returns:
            pandas DataFrame
        """
        sql = f"SELECT * FROM {table_name} LIMIT {limit}"
        return self.load_data_from_sql(sql, limit=None)

    def initialize_smart_dataframe(self, df: pd.DataFrame):
        """
        初始化 SmartDataframe（PandasAI 的核心对象）
        
        Args:
            df: pandas DataFrame
        """
        self.df = df
        try:
            self.smart_df = SmartDataframe(df, config={"llm": self.llm})
            print("SmartDataframe 初始化成功，可以开始自然语言查询")
        except Exception as e:
            print(f"SmartDataframe 初始化失败：{e}")
            raise

    def query(self, question: str, verbose: bool = True) -> Any:
        """
        使用自然语言查询数据
        
        Args:
            question: 自然语言问题
            verbose: 是否显示详细信息
            
        Returns:
            查询结果（可能是数据、图表等）
        """
        if self.smart_df is None:
            raise ValueError("请先加载数据并初始化 SmartDataframe")
        
        if verbose:
            print(f"\n问题：{question}")
            print("正在处理...")
        
        try:
            result = self.smart_df.chat(question)
            
            if verbose:
                print("查询完成")
                    
            return result
        except Exception as e:
            print(f"查询失败：{e}")
            raise

    def interactive_mode(self):
        """交互式查询模式"""
        if self.smart_df is None:
            print("请先加载数据")
            return
        
        print("\n" + "=" * 80)
        print("PandasAI 自然语言查询模式")
        print("=" * 80)
        print("提示:")
        print("  - 输入自然语言问题查询数据")
        print("  - 输入 'exit' 或 'quit' 退出")
        print("  - 输入 'show' 显示当前数据概览")
        print("  - 输入 'reload <sql>' 重新加载数据")
        print("=" * 80)
        
        while True:
            try:
                user_input = input("\n请输入问题：").strip()
                
                if not user_input:
                    continue
                
                if user_input.lower() in ['exit', 'quit', 'q']:
                    print("再见!")
                    break
                
                if user_input.lower() == 'show':
                    print(f"\n数据概览:")
                    print(f"   行数: {len(self.df)}")
                    print(f"   列数: {len(self.df.columns)}")
                    print(f"\n列名: {list(self.df.columns)}")
                    print(f"\n前 5 行数据:")
                    print(self.df.head())
                    continue
                
                if user_input.lower().startswith('reload '):
                    sql = user_input[7:].strip()
                    if sql:
                        try:
                            new_df = self.load_data_from_sql(sql)
                            self.initialize_smart_dataframe(new_df)
                            print("数据已重新加载")
                        except Exception as e:
                            print(f"重新加载失败：{e}")
                    continue
                
                # 执行自然语言查询
                result = self.query(user_input, verbose=False)
                
                # 显示结果
                if result is not None:
                    print("\n结果:")
                    if isinstance(result, pd.DataFrame):
                        print(result)
                    elif isinstance(result, str):
                        print(result)
                    else:
                        print(str(result))
                
            except KeyboardInterrupt:
                print("\n再见!")
                break
            except Exception as e:
                print(f"错误：{e}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="PandasAI 自然语言数据库查询工具")
    parser.add_argument('--sql', type=str, help='SQL 查询语句（用于加载数据）')
    parser.add_argument('--table', type=str, help='表名（用于加载数据）')
    parser.add_argument('--limit', type=int, default=10000, help='限制加载行数（默认 10000）')
    parser.add_argument('--query', type=str, help='直接执行自然语言查询（非交互模式）')
    parser.add_argument('--api-key', type=str, help='API 密钥（可选）')
    parser.add_argument('--base-url', type=str, help='API 基础 URL（可选）')
    
    args = parser.parse_args()
    
    # 初始化工具
    tool = PandasAIDatabaseQuery(api_key=args.api_key, base_url=args.base_url)
    
    # 加载数据
    if args.sql:
        df = tool.load_data_from_sql(args.sql, limit=args.limit)
    elif args.table:
        df = tool.load_data_from_table(args.table, limit=args.limit)
    else:
        # 交互式选择
        print("请选择数据加载方式:")
        print("  1. 输入 SQL 查询")
        print("  2. 输入表名")
        
        choice = input("\n请选择 (1/2): ").strip()
        
        if choice == "1":
            sql = input("请输入 SQL 查询: ").strip()
            if not sql:
                print("SQL 不能为空")
                return
            df = tool.load_data_from_sql(sql, limit=args.limit)
        elif choice == "2":
            table_name = input("请输入表名：").strip()
            if not table_name:
                print("表名不能为空")
                return
            df = tool.load_data_from_table(table_name, limit=args.limit)
        else:
            print("无效选择")
            return
    
    # 初始化 SmartDataframe
    tool.initialize_smart_dataframe(df)
    
    # 执行查询或进入交互模式
    if args.query:
        # 直接执行查询
        result = tool.query(args.query)
        if result is not None:
            print("\n结果:")
            if isinstance(result, pd.DataFrame):
                print(result)
            else:
                print(result)
    else:
        # 交互模式
        tool.interactive_mode()


if __name__ == "__main__":
    main()

