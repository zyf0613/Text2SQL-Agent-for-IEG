"""提示词管理器"""

import re
import time
import json
from typing import Dict, List
from pathlib import Path

from config.prompts import PromptConfig


class SelfOptimizingPromptManager:
    """自我优化的提示词管理器"""

    def __init__(self):
        self.prompt_config = PromptConfig()
        self.error_patterns = self._load_error_patterns()
        self.optimization_history = []

    def _load_error_patterns(self) -> Dict:
        """加载错误模式识别规则"""
        try:
            error_patterns_file = Path('config/error_patterns.json')
            if error_patterns_file.exists():
                with open(error_patterns_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"无法加载错误模式配置：{e}")

        # 默认错误模式
        return {
            'ambiguous_column': {
                'pattern': r"Column.*ambiguous",
                'solution': "当查询涉及多个表时，请使用表别名来避免列名歧义。确保在WHERE条件中正确指定每个列所属的表。"
            },
            'unknown_column': {
                'pattern': r"Column.*cannot be resolved",
                'solution': "请检查字段名是否正确，确保使用的字段存在于对应的表中。使用表别名明确指定字段来源。"
            },
            'unknown_table': {
                'pattern': r"Table.*doesn't exist",
                'solution': "请检查表名是否正确，确保使用的表存在于数据库中。"
            },
            'syntax_error': {
                'pattern': r"You have an error in your SQL syntax",
                'solution': "请检查SQL语法是否正确，特别是引号、括号和关键字的用法。"
            }
        }

    def analyze_error(self, error_message: str, sql: str, validation_details: Dict) -> str:
        """分析错误并提供改进建议（修复版）"""
        try:
            error_advice = "## 错误分析:\n"

            # 匹配已知错误模式
            for error_type, pattern_info in self.error_patterns.items():
                pattern = pattern_info.get('pattern', '')
                if pattern and re.search(pattern, error_message, re.IGNORECASE):
                    error_advice += f"- 错误类型: {error_type}\n"
                    error_advice += f"- 解决方案: {pattern_info.get('solution', '请检查SQL语法')}\n"

            # 基于验证详情提供建议
            if validation_details.get('tables_missing'):
                error_advice += f"- 缺失的表: {validation_details['tables_missing']}\n"

            if validation_details.get('columns_missing'):
                error_advice += "- 缺失的字段:\n"
                for missing_col in validation_details['columns_missing']:
                    error_advice += f"  - 表 {missing_col['table']} (别名 {missing_col['alias']}) 中不存在字段 {missing_col['column']}\n"

            # 特定错误类型的建议
            if "不存在字段" in error_message:
                if "itag" in error_message:
                    error_advice += "- ⭐重要提示: itag字段属于dim_vplayerid_vies_df表(别名b)，不是dws_mgamejp_login_user_activity_di表\n"
                elif "sgamecode" in error_message:
                    error_advice += "- ⭐重要提示: sgamecode字段属于dws_mgamejp_login_user_activity_di表(别名a)\n"
                elif "vplayerid" in error_message:
                    error_advice += "- ⭐重要提示: vplayerid字段属于dim_vplayerid_vies_df表(别名b)\n"

            # 检查日期格式
            if "'2025" in sql or "'2024" in sql:
                error_advice += "- 警告：日期字段 dtstatdate 应该是数字格式 (20250530)，不要加引号\n"

            # 检查字段归属
            if "a.itag" in sql:
                error_advice += "- 严重错误：itag 字段属于表 b(dim_vplayerid_vies_df)，不是表 a\n"

            # 检查GROUP BY
            if "SUM" in sql.upper() and "GROUP BY" not in sql.upper():
                error_advice += "- 警告：使用了 SUM 聚合函数但缺少 GROUP BY 子句\n"

            return error_advice
        except Exception as e:
            print(f"错误分析时发生异常：{e}")
            return f"## 错误分析失败\n原始错误: {error_message}"

    def optimize_prompt_based_on_errors(self) -> str:
        """基于错误历史优化提示词"""
        if len(self.optimization_history) < 3:
            return self.get_sql_generation_prompt()

        # 分析常见错误类型
        error_counts = {}
        for record in self.optimization_history[-10:]:  # 只看最近10个错误
            for error_type in self.error_patterns:
                if re.search(self.error_patterns[error_type]['pattern'], record['error'], re.IGNORECASE):
                    error_counts[error_type] = error_counts.get(error_type, 0) + 1

        # 基于常见错误优化提示词
        current_prompt = self.get_sql_generation_prompt()
        optimized_prompt = current_prompt

        for error_type, count in error_counts.items():
            if count >= 2:  # 如果某个错误出现2次以上，加强相关提示
                solution = self.error_patterns[error_type]['solution']
                if error_type == 'ambiguous_column' and "表别名" not in current_prompt:
                    optimized_prompt = optimized_prompt.replace("## 重要注意事项:",
                                                                f"## 重要注意事项:\n1. {solution}")
                elif error_type == 'unknown_column' and "字段名" not in current_prompt:
                    optimized_prompt += f"\n\n## 特别注意:\n{solution}"

        return optimized_prompt

    def get_sql_generation_prompt(self) -> str:
        """获取SQL生成提示词"""
        return self.prompt_config.get_prompt('sql_generation_prompt')

    def update_sql_prompt(self, new_prompt: str):
        """更新SQL生成提示词"""
        self.prompt_config.update_prompt('sql_generation_prompt', new_prompt)

    def show_current_prompt(self):
        """显示当前使用的提示词"""
        prompt = self.get_sql_generation_prompt()
        print("\n当前SQL生成提示词:")
        print("=" * 50)
        print(prompt)
        print("=" * 50)

    def reload_prompt_config(self):
        """重新加载提示词配置"""
        # 重新初始化配置
        self.prompt_config = PromptConfig()

    def optimize_prompt_automatically(self):
        """自动优化提示词"""
        new_prompt = self.optimize_prompt_based_on_errors()
        if new_prompt and new_prompt != self.get_sql_generation_prompt():
            self.update_sql_prompt(new_prompt)
            print("提示词已自动优化")
        else:
            print("ℹ️ 当前提示词已经是最优状态")