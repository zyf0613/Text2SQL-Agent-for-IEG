"""命令处理器"""

import time
from typing import List


class CommandHandler:
    """命令处理器"""

    def __init__(self, system):
        self.system = system

    def run(self):
        """运行命令处理循环"""
        while True:
            try:
                user_input = input("\n命令：").strip()

                if not user_input:
                    continue

                if user_input.lower() in ['exit', 'quit']:
                    print("再见！")
                    break

                self._handle_command(user_input)

            except KeyboardInterrupt:
                print("\n再见！")
                break
            except Exception as e:
                print(f"错误：{e}")

    def _handle_command(self, user_input: str):
        """处理用户命令"""
        if user_input.lower() == 'help':
            self.system.show_help()

        elif user_input.lower() == 'tables':
            self.system.show_table_info()

        elif user_input.lower().startswith('table '):
            table_name = user_input[6:].strip()
            self.system.show_table_info(table_name)

        elif user_input.lower() == 'questions':
            self.system.show_question_info()

        elif user_input.lower().startswith('question '):
            sql_id = user_input[9:].strip()
            self.system.show_question_info(sql_id)

        elif user_input.lower().startswith('q '):
            sql_id = user_input[2:].strip()
            result = self.system.execute_competition_question(sql_id)
            self._handle_sql_result(result)

        elif user_input.lower() == 'notebook_summary':
            self.system.show_notebook_summary()

        elif user_input.lower().startswith('find_similar '):
            question = user_input[13:].strip()
            self.system.find_similar_examples(question)

        elif user_input.lower().startswith('test_query '):
            # 测试查询性能
            sql = user_input[11:].strip()
            print(f"测试查询性能：{sql}")
            result = self.system.sql_executor.execute_with_limit(sql, limit=10)
            if result['status'] == 'success':
                print(f"测试查询成功，返回 {result['row_count']} 条记录")
                if result['result']:
                    for i, row in enumerate(result['result']):
                        print(f"  {i + 1}. {row}")
            else:
                print(f"测试查询失败：{result['error_message']}")

        elif user_input.lower().startswith('add_to_notebook '):
            # 格式: add_to_notebook <问题> | <SQL>
            parts = user_input[16:].strip().split('|', 1)
            if len(parts) == 2:
                question = parts[0].strip()
                sql = parts[1].strip()
                self.system.add_to_notebook(question, sql)
            else:
                print("格式：add_to_notebook <问题> | <SQL>")

        elif user_input.lower() == 'save_notebook':
            self.system.save_notebook()

        elif user_input.lower() == 'debug_validation':
            # 调试验证机制
            test_sql = "SELECT * FROM dwd_gamecode_user_behavior_hi WHERE dt = '2023-01-01'"
            is_valid, errors, details = self.system.validator.validate_sql_tables(test_sql)
            print(f"验证测试SQL: {test_sql}")
            print(f"验证结果: {is_valid}")
            print(f"错误信息: {errors}")
            print(f"验证详情: {details}")

        elif user_input.lower() == 'debug_tables':
            # 显示所有可用表
            tables = list(self.system.validator.table_info.keys())[:10]  # 显示前10个
            print(f"数据库中的表 (前10个): {tables}")
            print(f"总表数: {len(self.system.validator.table_info)}")

        elif user_input.lower().startswith('sql '):
            parts = user_input[4:].strip().split(' ', 1)
            if len(parts) < 1:
                print("格式：sql <问题> [表 1，表 2] [knowledge]")
                return

            question = parts[0]
            table_list = []
            knowledge = ""

            if len(parts) > 1:
                remaining = parts[1]
                if ' ' in remaining:
                    table_part, knowledge = remaining.split(' ', 1)
                    table_list = [t.strip() for t in table_part.split(',')]
                else:
                    table_list = [t.strip() for t in remaining.split(',')]

            print(f"\n生成SQL: {question}")
            if table_list:
                print(f"   使用表: {table_list}")
            if knowledge:
                print(f"   业务知识: {knowledge}")

            sql_response = self.system.generate_sql(question, table_list, knowledge)
            print(f"生成的SQL:\n{sql_response}")

            result = self.system.validate_and_retry_sql(sql_response, question, table_list, knowledge)
            self._handle_sql_result(result)

        elif user_input.lower().startswith('chat '):
            message = user_input[5:].strip()
            print(f"\n您：{message}")
            response = self.system.chat_with_llm(message)
            print(f"AI: {response}")

        elif user_input.lower() == 'prompt':
            self.system.show_current_prompt()

        elif user_input.lower().startswith('update_prompt '):
            new_prompt = user_input[13:].strip()
            self.system.update_sql_prompt(new_prompt)

        elif user_input.lower() == 'reload_prompt':
            self.system.reload_prompt_config()

        elif user_input.lower() == 'optimize_prompt':
            self.system.optimize_prompt_automatically()

        elif user_input.lower() == 'retry_history':
            self.system.show_retry_history()

        elif user_input.lower() == 'clear':
            self.system.clear_history()

        else:
            print("未知命令，输入 'help' 查看帮助")

    def _handle_sql_result(self, result):
        """处理SQL执行结果 - 显示全部结果"""
        if result['status'] == 'success':
            print(f"执行成功，返回 {result['row_count']} 条记录")
            if result['result']:
                print("全部结果:")
                for i, row in enumerate(result['result']):
                    print(f"  {i + 1}. {row}")

                # 如果结果太多，可以添加分页显示选项
                if result['row_count'] > 50:
                    print(f"结果较多，共 {result['row_count']} 条记录")
                    user_input = input("是否显示所有结果？(y/n): ")
                    if user_input.lower() != 'y':
                        print("只显示前10条结果:")
                        for i, row in enumerate(result['result'][:10]):
                            print(f"  {i + 1}. {row}")
                        print(f"... 还有 {result['row_count'] - 10} 条记录未显示")
        else:
            print(f"执行失败：{result['error_message']}")