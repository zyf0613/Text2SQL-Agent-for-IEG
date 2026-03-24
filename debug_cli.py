# debug_cli.py
"""
调试命令行工具
"""

from debug_system import DebugText2SQLSystem


class DebugCLI:
    """调试命令行接口"""

    def __init__(self):
        self.debug_system = None

    def run(self):
        """运行调试CLI"""
        print("=" * 80)
        print("Text2SQL 系统调试工具")
        print("=" * 80)
        
        # 询问运行模式
        print("\n选择运行模式:")
        print("  1. grok-code-fast-1-0825 直连模式")
        print("  2. 深度调试模式 (仅DeepSeek)")
        print("  3. gemini-3-pro-preview-thinking 直连模式")
        print("  4. gpt-5.2-codex-xhigh 直连模式")

        mode_choice = input("\n请选择模式 (1/2/3/4，默认1): ").strip()
        if mode_choice == "2":
            mode = "deepseek_only"
        elif mode_choice == "3":
            mode = "gpt5_only"
        elif mode_choice == "4":
            mode = "gpt5_thinking_all"
        else:
            mode = "grok"

        self.debug_system = DebugText2SQLSystem(mode=mode)

        while True:
            try:
                print("\n可用命令:")
                print("  debug <id>            - 调试单个题目（可直接输入数字，如：debug 1）")
                print("  debug_multi <id1> <id2> ... - 调试多个指定题目（可直接输入数字，如：debug_multi 1 5 10）")
                print("  debug_all             - 调试所有题目")
                print("  list                  - 列出所有题目")
                print("  exit                  - 退出")

                user_input = input("\n请输入命令: ").strip()

                if not user_input:
                    continue

                if user_input.lower() in ['exit', 'quit']:
                    print("再见!")
                    break

                self._handle_command(user_input)

            except KeyboardInterrupt:
                print("\n再见!")
                break
            except Exception as e:
                print(f"错误：{e}")

    def _normalize_sql_id(self, sql_id: str) -> str:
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

    def _handle_command(self, user_input: str):
        """处理用户命令"""
        parts = user_input.split()
        command = parts[0].lower()

        if command == 'debug' and len(parts) >= 2:
            sql_id = self._normalize_sql_id(parts[1])
            self.debug_system.debug_single_question(sql_id)

        elif command == 'debug_multi' and len(parts) >= 2:
            # 支持空格分隔的多个 sql_id
            sql_ids = parts[1:]
            # 也支持逗号分隔（如果用户输入了逗号）
            all_sql_ids = []
            for sql_id in sql_ids:
                # 如果包含逗号，分割
                if ',' in sql_id:
                    all_sql_ids.extend([s.strip() for s in sql_id.split(',') if s.strip()])
                else:
                    all_sql_ids.append(sql_id.strip())
            
            # 标准化所有 sql_id（将数字转换为 sql_数字）
            normalized_sql_ids = [self._normalize_sql_id(sql_id) for sql_id in all_sql_ids]
            
            # 验证所有 sql_id 是否存在
            valid_sql_ids = []
            invalid_sql_ids = []
            for sql_id in normalized_sql_ids:
                if sql_id in self.debug_system.system.competition_questions:
                    valid_sql_ids.append(sql_id)
                else:
                    invalid_sql_ids.append(sql_id)
            
            if invalid_sql_ids:
                print(f"以下题目不存在，将跳过：{', '.join(invalid_sql_ids)}")
            
            if valid_sql_ids:
                print(f"开始调试 {len(valid_sql_ids)} 道题目：{', '.join(valid_sql_ids)}")
                self.debug_system.debug_multiple_questions(valid_sql_ids)
            else:
                print("没有有效的题目ID")

        elif command == 'debug_all':
            all_sql_ids = list(self.debug_system.system.competition_questions.keys())
            sorted_ids = sorted(all_sql_ids, key=lambda x: int(x.split('_')[1]) if '_' in x else 0)
            self.debug_system.debug_multiple_questions(sorted_ids)

        elif command == 'list':
            self._list_questions()

        else:
            print("未知命令")

    def _list_questions(self):
        """列出所有题目"""
        questions = self.debug_system.system.competition_questions
        print(f"\n所有题目 ({len(questions)}道):")

        for sql_id in sorted(questions.keys(), key=lambda x: int(x.split('_')[1]) if '_' in x else 0):
            question_info = questions[sql_id]
            complexity = question_info.get('复杂度', '未知')
            tables = question_info.get('table_list', [])
            print(f"  {sql_id} ({complexity}): {question_info['question'][:80]}...")
            print(f"      涉及表: {tables}")


def main():
    """主函数"""
    cli = DebugCLI()
    cli.run()


if __name__ == "__main__":
    main()