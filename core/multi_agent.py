"""多智能体协调器 - DeepSeek + GPT-5.1 Codex"""

from typing import Dict, Any, Optional
from core.llm_client import DeepSeekR1LLM
from core.gpt5_client import GPT5CodexLLM


class MultiAgentCoordinator:
    """多智能体协调器 - 协调DeepSeek和GPT-5.1 Codex的工作流程"""

    def __init__(self):
        """初始化多智能体系统"""
        # 初始化DeepSeek（问题分析和优化）
        self.deepseek_agent = DeepSeekR1LLM()
        
        # 初始化GPT-5.1 Codex（SQL生成）
        self.gpt5_codex_agent = GPT5CodexLLM()
        
        print("多智能体系统初始化完成")
        print("   Agent 1: DeepSeek (问题分析与优化)")
        print("   Agent 2: GPT-5.1 Codex (SQL 生成)")

    def process_with_multi_agent(
        self,
        original_question: str,
        table_list: list,
        knowledge: str = "",
        table_schemas: str = "",
        business_knowledge: str = "",
        reasoning_effort: str = "high",
        enable_cache: bool = True
    ) -> Dict[str, Any]:
        """
        使用多智能体流程处理问题
        
        流程：
        1. DeepSeek分析原始问题，生成优化后的问题描述
        2. GPT-5.1 Codex基于优化后的问题生成SQL
        
        Args:
            original_question: 原始业务问题
            table_list: 涉及的表列表
            knowledge: 特定业务知识
            table_schemas: 表结构信息
            business_knowledge: 通用业务知识
            reasoning_effort: GPT-5.1推理力度
            enable_cache: 是否启用缓存
            
        Returns:
            包含完整处理流程的结果字典
        """
        result = {
            "status": "processing",
            "original_question": original_question,
            "deepseek_result": None,
            "gpt5_result": None,
            "final_sql": "",
            "thinking_process": "",
            "error_message": ""
        }

        # ========== 阶段1: DeepSeek分析和优化问题 ==========
        print("\n" + "=" * 80)
        print("阶段 1: DeepSeek 分析并优化问题")
        print("=" * 80)
        
        deepseek_prompt = self._build_deepseek_prompt(
            original_question, table_list, knowledge, table_schemas
        )
        
        deepseek_result = self.deepseek_agent.generate_sql_with_thinking(deepseek_prompt)
        result["deepseek_result"] = deepseek_result
        
        if deepseek_result["status"] != "success":
            result["status"] = "error"
            result["error_message"] = f"DeepSeek处理失败: {deepseek_result.get('error_message', '未知错误')}"
            return result
        
        # 提取DeepSeek优化后的问题描述
        # DeepSeek的思考过程通常包含对问题的深入分析和优化建议
        processed_question = self._extract_processed_question(
            deepseek_result["thinking_process"],
            deepseek_result["full_response"],
            original_question
        )
        
        print(f"\nDeepSeek 分析完成")
        print(f"优化后的问题描述:")
        print("-" * 40)
        print(processed_question)
        print("-" * 40)

        # ========== 阶段2: GPT-5.1 Codex生成SQL ==========
        print("\n" + "=" * 80)
        print("阶段 2: GPT-5.1 Codex 生成SQL")
        print("=" * 80)
        
        gpt5_result = self.gpt5_codex_agent.generate_sql_with_function_calling(
            processed_question=processed_question,
            table_schemas=table_schemas,
            business_knowledge=business_knowledge,
            reasoning_effort=reasoning_effort,
            enable_cache=enable_cache
        )
        
        result["gpt5_result"] = gpt5_result
        
        if gpt5_result["status"] != "success":
            result["status"] = "error"
            result["error_message"] = f"GPT-5.1 Codex生成失败: {gpt5_result.get('error_message', '未知错误')}"
            return result
        
        # 组合最终结果
        result["status"] = "success"
        result["final_sql"] = gpt5_result["pure_sql"]
        result["thinking_process"] = (
            f"=== DeepSeek分析 ===\n{deepseek_result['thinking_process']}\n\n"
            f"=== GPT-5.1 Codex思考 ===\n{gpt5_result['thinking_process']}"
        )
        
        print(f"\nGPT-5.1 Codex 生成完成")
        print(f"生成的SQL:")
        print("-" * 40)
        print(gpt5_result["pure_sql"])
        print("-" * 40)
        
        return result

    def _build_deepseek_prompt(
        self,
        question: str,
        table_list: list,
        knowledge: str,
        table_schemas: str
    ) -> str:
        """构建DeepSeek的分析提示词"""
        prompt = f"""你是一个专业的业务分析师和SQL需求专家。你的任务是深入分析业务问题，理解真实需求，并生成一个清晰、准确、完整的问题描述，供后续的SQL生成工具使用。

## 原始业务问题:
{question}

## 涉及的表:
{', '.join(table_list) if table_list else '未指定'}

## 表结构信息:
{table_schemas[:2000] if table_schemas else '无'}

## 特定业务知识:
{knowledge if knowledge else '无特定业务逻辑'}

## 你的任务:
1. **深入理解业务需求**: 仔细分析问题的真实意图，识别所有隐含条件和业务规则
2. **识别关键要素**: 
   - 需要查询哪些表和字段
   - 需要应用哪些过滤条件
   - 需要做什么样的聚合或计算
   - 输出格式和排序要求
3. **优化问题描述**: 生成一个清晰、结构化的问题描述，包含：
   - 核心业务目标
   - 详细的数据需求
   - 所有业务规则和约束条件
   - 输出要求

## 输出要求:
请生成一个优化后的问题描述，这个描述将被用于生成SQL查询。描述应该：
- 清晰明确，无歧义
- 包含所有必要的业务规则
- 明确指出需要使用的表和字段
- 说明数据过滤、聚合、排序等要求

请开始分析并生成优化后的问题描述:"""
        
        return prompt

    def _extract_processed_question(
        self,
        thinking_process: str,
        full_response: str,
        original_question: str
    ) -> str:
        """
        从DeepSeek的响应中提取优化后的问题描述
        
        策略：
        1. 优先从思考过程中提取结构化的分析
        2. 如果没有找到，使用完整响应
        3. 如果都失败，返回原始问题+思考过程
        """
        # 尝试从思考过程中提取优化描述
        if thinking_process and len(thinking_process) > 100:
            # 查找包含"问题描述"、"需求"、"要求"等关键词的部分
            lines = thinking_process.split('\n')
            processed_lines = []
            capture = False
            
            for line in lines:
                line_lower = line.lower()
                if any(keyword in line_lower for keyword in [
                    '问题描述', '优化后', '需求', '要求', '核心目标', 
                    '业务目标', '需要', '应该', '必须'
                ]):
                    capture = True
                
                if capture:
                    processed_lines.append(line)
                    
                    # 如果遇到明显的结束标记，停止
                    if any(marker in line_lower for marker in ['sql', '查询', '代码']):
                        break
            
            if processed_lines:
                processed = '\n'.join(processed_lines)
                if len(processed) > 50:  # 确保有足够内容
                    return processed
        
        # 如果思考过程不够，使用完整响应
        if full_response and len(full_response) > 100:
            # 移除SQL部分，保留分析部分
            if '```sql' in full_response:
                parts = full_response.split('```sql')
                if parts[0]:
                    return parts[0].strip()
            return full_response[:2000]  # 限制长度
        
        # 最后回退：原始问题 + 思考过程
        return f"{original_question}\n\n## DeepSeek分析:\n{thinking_process[:500]}"

