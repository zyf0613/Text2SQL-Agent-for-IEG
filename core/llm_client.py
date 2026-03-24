"""大模型客户端 - 使用DeepSeek API"""

import os
import time
from typing import Optional, Dict, Any
from openai import OpenAI
from config.api_keys import DEEPSEEK_API_KEY


class DeepSeekR1LLM:
    """DeepSeek API调用封装类（也支持其他兼容OpenAI API的模型）"""

    def __init__(self, model_name: str = "deepseek-reasoner", base_url: str = "https://api.deepseek.com",
                 api_key: Optional[str] = None, supports_top_p: bool = True):
        self.model_name = model_name
        self.base_url = base_url
        self.api_key = api_key or DEEPSEEK_API_KEY
        self.supports_top_p = supports_top_p

        # 初始化OpenAI客户端
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=base_url
        )
    
    def _get_model_display_name(self) -> str:
        """根据模型名称返回显示名称"""
        model_lower = self.model_name.lower()
        if "gemini" in model_lower:
            # Gemini 模型
            if "gemini-3-pro" in model_lower:
                return "Gemini 3 Pro"
            elif "gemini" in model_lower:
                return "Gemini"
            else:
                return "Gemini"
        elif "claude-opus" in model_lower or "claude-sonnet" in model_lower:
            # Claude 模型
            if "claude-opus" in model_lower:
                return "Claude Opus"
            elif "claude-sonnet" in model_lower:
                return "Claude Sonnet"
            else:
                return "Claude"
        elif "grok" in model_lower:
            return "Grok"
        elif "deepseek" in model_lower:
            return "DeepSeek"
        else:
            # 默认返回模型名称的简短版本
            return self.model_name.split('-')[0].title() if '-' in self.model_name else self.model_name

    def generate_sql_with_thinking(self, prompt: str, max_retries: int = 3) -> Dict[str, Any]:
        """生成SQL并保留思考过程（调试版本）"""
        # 根据模型名称确定显示名称
        model_display_name = self._get_model_display_name()
        
        for attempt in range(max_retries):
            try:
                print(f"调用 {model_display_name} API 生成SQL (尝试 {attempt + 1}/{max_retries})...")

                # 检查是否是 Grok 模型，使用不同的参数配置
                is_grok = "grok" in self.model_name.lower()
                
                # 构建消息
                messages = [
                    {
                        "role": "system",
                        "content": "你是一个专业的SQL专家，专注于生成准确、高效的StarRocks SQL查询语句。请仔细分析问题需求，确保生成的SQL语法正确且符合业务逻辑。"
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
                
                # Grok 模型只使用基本参数（参考官方示例）
                if is_grok:
                    call_params = {
                        "model": self.model_name,
                        "stream": False,
                        "messages": messages
                    }
                else:
                    # 其他模型使用完整参数
                    call_params = {
                        "model": self.model_name,
                        "messages": messages,
                        "temperature": 0.1,
                        "max_tokens": 64000,  # 增加token限制以容纳思考过程
                        "stream": False
                    }
                    if self.supports_top_p:
                        call_params["top_p"] = 0.8

                response = self.client.chat.completions.create(**call_params)

                response_text = response.choices[0].message.content
                print("API 调用成功")

                # 分离思考过程和SQL
                thinking, pure_sql = self._extract_thinking_and_sql(response_text)

                return {
                    "status": "success",
                    "full_response": response_text,
                    "thinking_process": thinking,
                    "pure_sql": pure_sql,
                    "attempt": attempt + 1
                }

            except Exception as e:
                print(f"{model_display_name} API 调用失败 (尝试 {attempt + 1}/{max_retries}): {e}")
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
                        "pure_sql": "SELECT 1;",  # 默认SQL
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

        # 查找以SELECT/WITH开行的行
        lines = response_text.split('\n')
        sql_lines = []
        for line in lines:
            line_stripped = line.strip()
            if line_stripped.upper().startswith(('SELECT', 'WITH', 'INSERT', 'UPDATE', 'DELETE')):
                sql_lines.append(line_stripped)
            elif sql_lines and line_stripped and not line_stripped.startswith('--'):
                sql_lines.append(line_stripped)

        return ' '.join(sql_lines) if sql_lines else "SELECT 1;"

    # 保持原有方法兼容性
    def generate_sql(self, prompt: str, max_retries: int = 3) -> str:
        """兼容性方法"""
        result = self.generate_sql_with_thinking(prompt, max_retries)
        return result["pure_sql"]

    def chat(self, message: str, context: str = "") -> str:
        """对话接口"""
        full_prompt = f"{context}\n\n## 当前问题:\n{message}\n\n请根据以上信息回答问题:"
        return self.generate_sql(full_prompt)
