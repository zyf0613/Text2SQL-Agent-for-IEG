"""GPT-5.1 Codex客户端 - 用于SQL生成"""

import time
from typing import Optional, Dict, Any
from openai import OpenAI
from config.api_keys import GPT5_API_KEY, GPT5_BASE_URL


class GPT5CodexLLM:
    """GPT-5.1 Codex API调用封装类 - 专门用于SQL生成"""

    def __init__(self, model_name: str = "gpt-5.1-codex", base_url: str = None):
        self.model_name = model_name
        self.base_url = base_url or GPT5_BASE_URL

        # 初始化OpenAI客户端
        self.client = OpenAI(
            api_key=GPT5_API_KEY,
            base_url=self.base_url
        )

    def generate_sql_with_function_calling(
        self,
        processed_question: str,
        table_schemas: str = "",
        business_knowledge: str = "",
        reasoning_effort: str = "high",
        enable_cache: bool = True,
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """
        使用GPT-5.1 Codex生成SQL，支持Function Calling
        
        Args:
            processed_question: DeepSeek处理后的优化问题
            table_schemas: 表结构信息
            business_knowledge: 业务知识
            reasoning_effort: 推理力度 ("none", "low", "high")
            enable_cache: 是否启用24小时缓存
            max_retries: 最大重试次数
            
        Returns:
            包含status, sql, thinking_process等的字典
        """
        for attempt in range(max_retries):
            try:
                print(f"调用GPT-5.1 Codex 生成SQL (尝试 {attempt + 1}/{max_retries})...")
                print(f"   推理模式: {reasoning_effort}, 缓存: {'启用' if enable_cache else '禁用'}")

                # 验证表结构信息
                if not table_schemas or table_schemas.strip() == "" or "未找到" in table_schemas:
                    print(f"警告：GPT-5.1 Codex 收到的表结构信息可能不完整")
                    print(f"   表结构信息预览: {table_schemas[:200] if table_schemas else 'None'}...")
                
                # 构建系统提示词（会被缓存）
                system_prompt = f"""你是一个专业的StarRocks SQL专家，具有20年游戏业务经验。
你的任务是基于业务问题和表结构信息，生成准确、完整、高效的StarRocks SQL查询。

## 核心要求:
1. 必须生成完整、复杂的业务SQL，绝对不能返回简单的测试SQL如SELECT 1
2. 仔细检查所有字段名和表名的拼写，确保与表结构完全一致
3. 使用表别名(a、b等)避免字段歧义
4. 确保GROUP BY包含所有非聚合字段
5. 日期字段使用数字格式(YYYYMMDD)，不加引号
6. JOIN条件要明确指定字段来源，确保数据类型匹配
7. 列别名中禁止使用减号-、空格等特殊字符，使用下划线_或驼峰命名法
8. 只使用StarRocks支持的函数和语法

## 表结构信息:
{table_schemas if table_schemas and table_schemas.strip() else "警告：表结构信息为空，请根据问题推断表结构"}

## 业务知识:
{business_knowledge[:2000] if business_knowledge else "无特定业务逻辑"}
"""

                # 构建用户消息
                user_message = f"""## 业务问题（已由DeepSeek优化处理）:
{processed_question}

请基于以上信息生成完整且正确的StarRocks SQL查询。
要求：
1. 先生成详细的思考分析过程
2. 然后生成完整可执行的SQL代码
3. 确保SQL语法正确且符合StarRocks规范
"""

                # 准备调用参数
                call_params = {
                    "model": self.model_name,
                    "reasoning_effort": reasoning_effort,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_message}
                    ],
                    "temperature": 0,
                    "max_tokens": 64000,
                    "stream": False
                }

                # 如果启用缓存，添加缓存参数
                if enable_cache:
                    call_params["prompt_cache_retention"] = "24h"

                # 添加Function Calling工具（如果需要）
                # 这里可以根据需要添加代码补丁、Shell等工具
                # call_params["tools"] = [
                #     {"type": "apply_patch"},
                #     {"type": "shell"}
                # ]

                # 调用API
                response = self.client.chat.completions.create(**call_params)

                response_text = response.choices[0].message.content
                print("GPT-5.1 Codex API 调用成功")

                # 分离思考过程和SQL
                thinking, pure_sql = self._extract_thinking_and_sql(response_text)

                return {
                    "status": "success",
                    "full_response": response_text,
                    "thinking_process": thinking,
                    "pure_sql": pure_sql,
                    "attempt": attempt + 1,
                    "model": self.model_name,
                    "reasoning_effort": reasoning_effort
                }

            except Exception as e:
                print(f"GPT-5.1 Codex API 调用失败 (尝试 {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    print(f"{wait_time}秒后重试...")
                    time.sleep(wait_time)
                else:
                    return {
                        "status": "error",
                        "error_message": str(e),
                        "full_response": "",
                        "thinking_process": "",
                        "pure_sql": "SELECT 1;",
                        "attempt": attempt + 1
                    }

        return {
            "status": "error",
            "error_message": "所有重试尝试均失败",
            "full_response": "",
            "thinking_process": "",
            "pure_sql": "SELECT 1;",
            "attempt": max_retries
        }

    def _extract_thinking_and_sql(self, response_text: str) -> tuple[str, str]:
        """
        分离思考过程和SQL代码
        
        增强功能：
        1. 更好地识别思考过程标记（包括emoji、中文、英文标记）
        2. 更好地识别SQL代码块
        3. 移除分隔线和特殊标记
        """
        if not response_text:
            return "", "SELECT 1;"

        # 查找思考过程（通常在SQL之前）
        thinking_parts = []
        sql_parts = []

        lines = response_text.split('\n')
        in_thinking = False
        in_sql = False

        # 定义思考过程标记（更全面）
        thinking_markers = [
            '思考:', '分析:', '首先', '然后', '最后', '步骤', '过程',
            'thinking', 'analysis', 'step', 'process', 'reasoning'
        ]
        
        # 定义SQL关键字
        sql_keywords = ['SELECT', 'WITH', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP']

        for line in lines:
            line_stripped = line.strip()
            
            # 跳过空行和分隔线
            if not line_stripped or line_stripped.replace('-', '').replace('=', '').strip() == '':
                continue

            # 检测思考过程标记（更全面的检测）
            line_lower = line_stripped.lower()
            is_thinking_marker = any(marker in line_lower for marker in thinking_markers)
            
            if is_thinking_marker:
                in_thinking = True
                in_sql = False
                # 如果是标记行本身，不收集到thinking_parts（避免重复）
                if not any(line_stripped.upper().startswith(keyword) for keyword in sql_keywords):
                    continue

            # 检测SQL代码块
            elif (line_stripped.startswith('```sql') or 
                  any(line_stripped.upper().startswith(keyword) for keyword in sql_keywords)):
                in_thinking = False
                in_sql = True
                if line_stripped.startswith('```sql'):
                    continue  # 跳过代码块标记

            # 检测代码块结束
            elif line_stripped == '```' or line_stripped.startswith('```'):
                in_sql = False
                continue

            # 收集内容
            if in_sql and line_stripped:
                sql_parts.append(line)
            elif in_thinking and line_stripped:
                # 如果这行看起来像SQL，不要收集到thinking
                if not any(line_stripped.upper().startswith(keyword) for keyword in sql_keywords):
                    thinking_parts.append(line)
            elif not in_thinking and not in_sql and line_stripped:
                # 默认认为是思考过程（除非看起来像SQL）
                if any(line_stripped.upper().startswith(keyword) for keyword in sql_keywords):
                    in_sql = True
                    sql_parts.append(line)
                else:
                    thinking_parts.append(line)

        thinking = '\n'.join(thinking_parts) if thinking_parts else ""
        sql = '\n'.join(sql_parts) if sql_parts else ""

        # 如果没能分离，尝试其他方法
        if not sql.strip() or sql == thinking:
            sql = self._extract_pure_sql_fallback(response_text)
            # 如果fallback成功，从原始响应中移除SQL部分作为thinking
            if sql and sql != "SELECT 1;" and sql in response_text:
                thinking = response_text.replace(sql, "").strip()

        # 如果thinking为空，使用原始响应（移除SQL部分）
        if not thinking.strip() and sql.strip() and sql != "SELECT 1;":
            thinking = response_text.replace(sql, "").strip()

        return thinking, sql

    def _extract_pure_sql_fallback(self, response_text: str) -> str:
        """备用的SQL提取方法"""
        import re

        # 查找SQL代码块
        if "```sql" in response_text:
            match = re.search(r'```sql\s*(.*?)\s*```', response_text, re.DOTALL)
            if match:
                return match.group(1).strip()

        # 查找以SELECT/WITH开头的行
        lines = response_text.split('\n')
        sql_lines = []
        for line in lines:
            line_stripped = line.strip()
            if line_stripped.upper().startswith(('SELECT', 'WITH', 'INSERT', 'UPDATE', 'DELETE')):
                sql_lines.append(line_stripped)
            elif sql_lines and line_stripped and not line_stripped.startswith('--'):
                sql_lines.append(line_stripped)

        return ' '.join(sql_lines) if sql_lines else "SELECT 1;"

