# debug_system.py
"""
调试模式系统 - 逐个题目调试并输出详细信息
"""

import json
import time
import pymysql
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path
from decimal import Decimal

from core.system import Text2SQLSystem
from config.database import DB_CONFIG
from core.multi_agent import MultiAgentCoordinator
from core.llm_client import DeepSeekR1LLM
from config.api_keys import GPT5_API_KEY, GPT5_BASE_URL
from tools.sql_exe import execute_sql_with_pymysql, DecimalEncoder


class DebugText2SQLSystem:
    """调试版Text2SQL系统"""

    def __init__(self, debug_output_dir: str = "debug_results", insert_sql_file: str = None,
                 sql_prompts_file: str = None, use_multi_agent: Optional[bool] = None,
                 mode: Optional[str] = None):
        self.system = Text2SQLSystem(DB_CONFIG)
        self.debug_output_dir = Path(debug_output_dir)
        self.debug_output_dir.mkdir(exist_ok=True)

        # 模式配置
        # mode优先级最高，其次兼容旧参数use_multi_agent
        if mode is None:
            if use_multi_agent is None:
                mode = "grok"
            else:
                mode = "grok" if use_multi_agent else "deepseek_only"

        allowed_modes = {"grok", "deepseek_only", "gpt5_only", "gpt5_thinking_all"}
        if mode not in allowed_modes:
            raise ValueError(f"不支持的模式: {mode}，可选值: {allowed_modes}")

        self.mode = mode
        self.use_grok = mode == "grok"
        self.use_gpt5_only = mode == "gpt5_only"
        self.use_gpt5_thinking_all = mode == "gpt5_thinking_all"

        if self.use_grok:
            self.multi_agent = None
            self.gpt5_direct_llm = DeepSeekR1LLM(
                model_name="grok-code-fast-1-0825",
                base_url=GPT5_BASE_URL,
                api_key=GPT5_API_KEY,
                supports_top_p=False
            )
            print("Grok 直连模式已启用")
        elif self.use_gpt5_only:
            self.multi_agent = None
            self.gpt5_direct_llm = DeepSeekR1LLM(
                model_name="gemini-3-pro-preview-thinking",
                base_url=GPT5_BASE_URL,
                api_key=GPT5_API_KEY,
                supports_top_p=False
            )
            print("Gemini 3 Pro 直连模式已启用")
        elif self.use_gpt5_thinking_all:
            self.multi_agent = None
            self.gpt5_direct_llm = DeepSeekR1LLM(
                model_name="gpt-5.2-codex-xhigh",
                base_url=GPT5_BASE_URL,
                api_key=GPT5_API_KEY,
                supports_top_p=False
            )
            print("gpt-5.2-codex-xhigh 直连模式已启用")
        else:
            self.multi_agent = None
            self.gpt5_direct_llm = None
            print("单智能体模式 (仅 DeepSeek)")

        # 设置默认的文件路径
        if insert_sql_file is None:
            insert_sql_file = "insert_sql.json"
        if sql_prompts_file is None:
            sql_prompts_file = "sql_prompts.json"

        # 加载表数据内容
        self.table_data = self._load_table_data(insert_sql_file)

        # 加载专属提示词
        self.sql_prompts = self._load_sql_prompts(sql_prompts_file)

        # 启用笔记本
        if hasattr(self.system, 'notebook') and self.system.notebook:
            print("笔记本已启用")
        else:
            print("笔记本未启用")

    def _load_table_data(self, insert_sql_file: str) -> Dict[str, List[Dict]]:
        """加载表数据内容"""
        try:
            file_path = Path(insert_sql_file)
            if not file_path.exists():
                # 尝试在项目根目录查找
                project_root = Path(__file__).parent.parent
                file_path = project_root / insert_sql_file

            if not file_path.exists():
                print(f"警告：未找到表数据文件 {insert_sql_file}")
                print(f"   已搜索路径: {Path(insert_sql_file).absolute()}")
                print(f"   和路径: {file_path.absolute()}")
                return {}

            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 按sql_id组织数据
            table_data = {}
            for item in data:
                sql_id = item.get('sql_id')
                if sql_id not in table_data:
                    table_data[sql_id] = []
                table_data[sql_id].append(item)

            print(f"已从 {file_path} 加载 {len(data)} 条表数据记录，覆盖 {len(table_data)} 个题目")
            return table_data
        except Exception as e:
            print(f"加载表数据文件失败：{e}")
            return {}

    def _load_sql_prompts(self, sql_prompts_file: str) -> Dict[str, str]:
        """加载专属提示词"""
        try:
            file_path = Path(sql_prompts_file)
            if not file_path.exists():
                # 尝试在项目根目录查找
                project_root = Path(__file__).parent.parent
                file_path = project_root / sql_prompts_file

            if not file_path.exists():
                print(f"警告：未找到专属提示词文件 {sql_prompts_file}")
                print(f"   已搜索路径: {Path(sql_prompts_file).absolute()}")
                print(f"   和路径: {file_path.absolute()}")
                return {}

            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 按sql_id组织数据
            sql_prompts = {}
            if isinstance(data, list):
                for item in data:
                    sql_id = item.get('sql_id')
                    prompt = item.get('prompt')
                    if sql_id and prompt:
                        sql_prompts[sql_id] = prompt
            elif isinstance(data, dict):
                # 如果已经是字典格式，直接使用
                sql_prompts = data

            print(f"已从 {file_path} 加载 {len(sql_prompts)} 条专属提示词")
            if sql_prompts:
                print(f"   包含的题目ID: {list(sql_prompts.keys())}")
            return sql_prompts
        except Exception as e:
            print(f"加载专属提示词文件失败：{e}")
            return {}

    def debug_single_question(self, sql_id: str, max_retries: int = 3) -> Dict[str, Any]:
        """调试单个题目"""
        if sql_id not in self.system.competition_questions:
            return {"status": "error", "error_message": f"未找到题目: {sql_id}"}

        question_info = self.system.competition_questions[sql_id]
        question = question_info['question']
        table_list = question_info.get('table_list', [])
        knowledge = question_info.get('knowledge', '')

        print(f"\n{'=' * 80}")
        print(f"开始调试题目：{sql_id}")
        print(f"{'=' * 80}")
        print(f"问题：{question}")
        print(f"涉及表：{table_list}")
        if knowledge:
            print(f"业务知识：{knowledge}")

        # 检查是否有专属提示词
        # 注意：即使在 grok、gpt5_only 或 gpt5_thinking_all 模式下，我们也需要检查是否有专属提示词，以便正确传递给验证函数
        special_prompt_text = self.sql_prompts.get(sql_id, "")
        has_special_prompt = bool(special_prompt_text)
        
        # 在 grok、gpt5_only 或 gpt5_thinking_all 模式下，虽然不加载专属提示词，但需要正确设置标志
        if self.use_grok or self.use_gpt5_only or self.use_gpt5_thinking_all:
            # grok、gpt5_only 或 gpt5_thinking_all 模式下不使用专属提示词，但保持标志正确
            special_prompt_text = ""  # 传递给 _build_debug_prompt 时为空
            has_special_prompt = False  # 但标志要正确设置
        else:
            # 其他模式下正常加载
            if has_special_prompt:
                print(f"本题有专属提示词")

        debug_record = {
            "sql_id": sql_id,
            "question": question,
            "table_list": table_list,
            "knowledge": knowledge,
            "has_special_prompt": has_special_prompt,
            "start_time": datetime.now().isoformat(),
            "attempts": []
        }

        previous_error = None
        for attempt in range(max_retries):
            print(f"\n=== 第 {attempt + 1} 次尝试 ===")

            attempt_record = {
                "attempt_number": attempt + 1,
                "timestamp": datetime.now().isoformat()
            }
            prompt_used = None

            # 生成SQL（带思考过程）
            if self.use_grok and self.gpt5_direct_llm:
                # 使用 grok-code-fast-1-0825 直连模式
                print("使用 grok-code-fast-1-0825 生成SQL...")
                prompt = self._build_debug_prompt(sql_id, question, table_list, knowledge, previous_error,
                                                 special_prompt_text)

                # 检查提示词完整性
                self._validate_prompt(prompt, sql_id, table_list, has_special_prompt, question, previous_error)

                llm_result = self.gpt5_direct_llm.generate_sql_with_thinking(prompt)
                llm_result["multi_agent"] = False
                llm_result["mode"] = "grok"
                llm_result["model_name"] = "grok-code-fast-1-0825"
                prompt_used = prompt
            elif (self.use_gpt5_only or self.use_gpt5_thinking_all) and self.gpt5_direct_llm:
                # 使用直连模型（Gemini 3 Pro 或 gpt-5.2-codex-xhigh）
                model_display_name = "gpt-5.2-codex-xhigh" if self.use_gpt5_thinking_all else "gemini-3-pro-preview-thinking"
                print(f"使用 {model_display_name} 生成SQL...")
                prompt = self._build_debug_prompt(sql_id, question, table_list, knowledge, previous_error,
                                                 special_prompt_text)

                # 检查提示词完整性
                self._validate_prompt(prompt, sql_id, table_list, has_special_prompt, question, previous_error)

                llm_result = self.gpt5_direct_llm.generate_sql_with_thinking(prompt)
                llm_result["multi_agent"] = False
                llm_result["mode"] = "gpt5_thinking_all" if self.use_gpt5_thinking_all else "gpt5_only"
                llm_result["model_name"] = model_display_name
                prompt_used = prompt
            else:
                # 使用单智能体模式（仅DeepSeek）
                print("调用 DeepSeek 生成SQL...")
                prompt = self._build_debug_prompt(sql_id, question, table_list, knowledge, previous_error,
                                                 special_prompt_text)

                # 检查提示词完整性
                self._validate_prompt(prompt, sql_id, table_list, has_special_prompt, question, previous_error)

                llm_result = self.system.llm.generate_sql_with_thinking(prompt)
                
                # 标记为单智能体模式
                llm_result["multi_agent"] = False
                prompt_used = prompt

            # 检查SQL质量
            if llm_result["status"] == "success" and self._is_sql_too_simple(llm_result["pure_sql"]):
                print("检测到过于简单的 SQL，要求重新生成...")
                if self.use_grok and self.gpt5_direct_llm:
                    # grok模式下重新生成
                    llm_result = self.gpt5_direct_llm.generate_sql_with_thinking(
                        prompt + "\n\n注意：刚才生成的SQL 过于简单，请重新生成完整的业务 SQL。"
                    )
                    llm_result["multi_agent"] = False
                    llm_result["mode"] = "grok"
                    llm_result["model_name"] = "grok-code-fast-1-0825"
                elif (self.use_gpt5_only or self.use_gpt5_thinking_all) and self.gpt5_direct_llm:
                    # 直连模型模式下重新生成
                    model_display_name = "gpt-5.2-codex-xhigh" if self.use_gpt5_thinking_all else "gemini-3-pro-preview-thinking"
                    llm_result = self.gpt5_direct_llm.generate_sql_with_thinking(
                        prompt + "\n\n注意：刚才生成的SQL 过于简单，请重新生成完整的业务 SQL。"
                    )
                    llm_result["multi_agent"] = False
                    llm_result["mode"] = "gpt5_thinking_all" if self.use_gpt5_thinking_all else "gpt5_only"
                    llm_result["model_name"] = model_display_name
                else:
                    # 单智能体模式下重新生成
                    llm_result = self.system.llm.generate_sql_with_thinking(
                        prompt + "\n\n注意：刚才生成的SQL 过于简单，请重新生成完整的业务 SQL。"
                    )

            attempt_record["llm_result"] = llm_result
            
            # 记录模式信息
            attempt_record["multi_agent_mode"] = False
            if prompt_used:
                attempt_record["prompt_used"] = prompt_used
            if self.use_grok or self.use_gpt5_only or self.use_gpt5_thinking_all:
                if self.use_grok:
                    default_model = "grok-code-fast-1-0825"
                elif self.use_gpt5_thinking_all:
                    default_model = "gpt-5.2-codex-xhigh"
                else:
                    default_model = "gemini-3-pro-preview-thinking"
                attempt_record["gpt5_direct_model"] = llm_result.get(
                    "model_name", default_model
                )

            print(f"模型响应状态：{llm_result['status']}")

            if llm_result["status"] == "success":
                print(f"模型思考过程:")
                print("-" * 40)
                print(llm_result["thinking_process"])
                print("-" * 40)

                print(f"生成的SQL:")
                print("-" * 40)
                print(llm_result["pure_sql"])
                print("-" * 40)

                # 提取SQL（仅提取，不修改SQL内容）
                from utils.sql_parser import extract_pure_sql
                extracted_sql = extract_pure_sql(llm_result["pure_sql"])
                debug_record["final_sql"] = extracted_sql
                
                # 自动执行SQL并获取结果
                print(f"\n开始执行 SQL...")
                execution_result = self._execute_sql_directly(extracted_sql, sql_id)
                debug_record["final_result"] = execution_result
                
                if execution_result["status"] == "success":
                    print(f"SQL 执行成功，返回 {len(execution_result.get('result', []))} 条记录")
                else:
                    print(f"SQL 执行失败：{execution_result.get('error_message', '未知错误')}")
                
                debug_record["status"] = "success"
                debug_record["total_attempts"] = attempt + 1

                print(f"第 {attempt + 1} 次尝试生成SQL 成功")
                break
            else:
                model_error = llm_result.get('error_message', '未知错误')
                print(f"模型调用失败：{model_error}")
                previous_error = f"模型生成失败: {model_error}"

            debug_record["attempts"].append(attempt_record)

            # 如果不是最后一次尝试，等待后继续
            if attempt < max_retries - 1:
                wait_time = 2
                print(f"等待{wait_time}秒后重试...")
                time.sleep(wait_time)

        # 如果没有成功尝试
        if "status" not in debug_record:
            debug_record["status"] = "failed"
            debug_record["total_attempts"] = max_retries

        debug_record["end_time"] = datetime.now().isoformat()
        debug_record["duration_seconds"] = (datetime.fromisoformat(debug_record["end_time"]) -
                                            datetime.fromisoformat(debug_record["start_time"])).total_seconds()

        # 保存调试记录
        self._save_debug_record(sql_id, debug_record)

        print(f"\n调试记录已保存到：{self.debug_output_dir / f'{sql_id}_debug.json'}")

        return debug_record

    def _build_debug_prompt(self, sql_id: str, question: str, table_list: List[str], knowledge: str,
                            previous_error: str = None, special_prompt_text: str = "") -> str:
        """构建调试用提示词 - 完整信息版"""
        # 显示完整的表结构信息，不截断
        table_schemas = self._build_complete_table_schemas(table_list)

        # 获取表数据内容
        table_data_content = self._build_table_data_content(sql_id, table_list)

        # 获取专属提示词（用于单独显示）
        special_prompt_section = self._build_special_prompt(sql_id, special_prompt_text)

        # 构建完整的业务规则部分，包含：
        # 1. 题目中的knowledge
        # 2. learned_knowledge.json的内容
        # 3. 专属提示词的内容
        knowledge_section = self._build_complete_knowledge_section(sql_id, knowledge, special_prompt_text)

        # 错误反馈处理
        error_section = ""
        if previous_error:
            if "SELECT 1" in previous_error:
                error_section = f"""
    ## 重要纠正:
    前次生成了过于简单的SQL(SELECT 1)，这是不可接受的！
    必须生成完整、复杂的业务SQL来回答这个问题。
    """
            else:
                error_section = f"\n## 前次错误:\n{previous_error}\n请修正这个错误。"

        # 完整信息的提示词
        # 注意：专属提示词已经包含在knowledge_section的业务规则模块中了，这里不再单独显示
        prompt = f"""你是一名极其优秀具有20年经验的游戏业务和精通StarRocks的写SQL代码的专家。请为以下复杂的业务问题一次性生成完整且准确的SQL查询(数据库是老版本StarRocks,必须使用最原始的sql语句，并禁止使用临时表！)。
    ## 业务问题:
    {question}
    ## 涉及的核心表:
    {', '.join(table_list) if table_list else '未指定表'}
    ## 完整表结构信息:
    {table_schemas}
    ## 与题目相关的表的具体内容：
    {table_data_content}
    ## 业务规则:
    {knowledge_section}
    {error_section}
    请生成StarRocks SQL代码。
    注意事项：
    1.严禁输出思考过程！请直接写出正确的可运行的SQL代码。
    2.精确分析问题需求，不要瞎编表名和字段名。
    3.我的StarRocks版本很低，不要嫌麻烦，必须用最基础原始的sql。
    4.输出结果要把全为0的答案过滤掉，只输出有值的答案。
    5.可使用表别名避免字段歧义，列别名中禁止使用减号-、空格等特殊字符,使用下划线_或驼峰命名法代替减号。
    6.如需生成日期序列，必须使用以下StarRocks兼容方法：使用现有业务表的日期字段通过DISTINCT获取、使用数字表（如系统表）结合DATE_ADD生成、使用UNION ALL手动构造有限序列。
    """
        return prompt


    def _build_special_prompt(self, sql_id: str, prompt_text: Optional[str] = None) -> str:
        """构建专属提示词部分"""
        # 如果明确传入了空字符串（例如 gpt5_only 模式），则不加载专属提示词
        if prompt_text == "":
            return ""
        
        # 否则，使用传入的 prompt_text 或从 sql_prompts 中获取
        prompt_content = prompt_text if prompt_text is not None else self.sql_prompts.get(sql_id, "")
        
        if prompt_content:
            print(f"为题目 {sql_id} 加载专属提示词")
            print(f"专属提示词内容: {prompt_content[:200]}...")  # 只显示前200字符
            return f"\n## 专属提示词（本题特有）:\n{prompt_content}\n"
        else:
            print(f"题目 {sql_id} 没有专属提示词")
            return ""

    def _build_table_data_content(self, sql_id: str, table_list: List[str]) -> str:
        """构建表数据内容（只显示2行样例，严格控制提示词长度）"""
        if not self.table_data or sql_id not in self.table_data:
            return "无表数据内容"

        table_data_items = self.table_data[sql_id]
        content = ""

        for item in table_data_items:
            table_name = item.get('table_name', '未知表')
            insert_sql = item.get('insert_sql', '')

            # 从INSERT语句中提取数据行
            if 'VALUES' in insert_sql.upper():
                values_part = insert_sql.upper().split('VALUES')[-1].strip()
                
                # 分割数据行
                lines = values_part.split('),')
                
                # 只取前2行，并清理格式
                sample_lines = []
                for i, line in enumerate(lines[:2]):
                    cleaned_line = line.strip(' ()').strip()
                    if cleaned_line:
                        sample_lines.append(cleaned_line)
                
                if sample_lines:
                    content += f"\n### {table_name} 数据样例:\n"
                    # 只显示前2行实际数据，不显示完整的数据格式字符串
                    for i, line in enumerate(sample_lines, 1):
                        # 限制每行长度，避免过长
                        if len(line) > 200:
                            line = line[:200] + "..."
                        content += f"第{i}行: {line}\n"
                    
                    if len(lines) > 2:
                        content += f"... 还有 {len(lines) - 2} 行数据（已省略）\n"

        return content if content else "无表数据内容"

    def _build_complete_table_schemas(self, table_list: List[str]) -> str:
        """构建完整的表结构信息，不截断任何字段"""
        schemas = ""

        if not table_list:
            return "无表结构信息（表列表为空）"

        # 去重表名，保持顺序
        seen_tables = set()
        unique_table_list = []
        for table_name in table_list:
            if table_name not in seen_tables:
                seen_tables.add(table_name)
                unique_table_list.append(table_name)

        found_tables = 0
        for table_name in unique_table_list:
            table_info = self.system._find_table_info(table_name)
            if table_info:
                found_tables += 1
                schemas += f"\n### {table_name}\n"
                schemas += f"描述: {table_info.get('table_description', '无描述')}\n"

                columns = table_info.get('columns', [])
                if columns:
                    schemas += "字段列表:\n"
                    # 显示所有字段，不进行任何截断
                    for col in columns:
                        col_name = col.get('col') or col.get('name') or 'unknown'
                        col_type = col.get('type', 'unknown')
                        col_desc = col.get('description', col.get('comment', '无描述'))
                        schemas += f"- {col_name} ({col_type}): {col_desc}\n"
                    schemas += f"\n总字段数: {len(columns)}\n"
                else:
                    schemas += "警告：表结构信息中未找到字段列表\n"
            else:
                schemas += f"\n### {table_name}\n"
                schemas += f"警告：未找到表 {table_name} 的结构信息\n"
                schemas += f"   请检查表名是否正确，或检查 schema.json 文件是否包含该表\n"

        if not schemas.strip():
            return "警告：所有表的结构信息都未找到，请检查表名和 schema.json 文件"
        
        # 如果至少找到一个表的结构信息，就认为表结构信息是有效的
        if found_tables == 0:
            return f"警告：所有表的结构信息都未找到，请检查表名和 schema.json 文件\n{schemas}"

        return schemas

    def _build_complete_knowledge_section(self, sql_id: str, question_knowledge: str, special_prompt_text: str) -> str:
        """构建完整的业务规则部分，包含题目knowledge、learned_knowledge.json和专属提示词"""
        sections = []
        
        # 1. 题目中的knowledge
        if question_knowledge and question_knowledge.strip():
            sections.append(f"### 题目业务知识:\n{question_knowledge}")
        
        # 2. learned_knowledge.json的内容
        learned_knowledge_content = self._load_learned_knowledge()
        if learned_knowledge_content:
            sections.append(f"### 学习到的业务知识:\n{learned_knowledge_content}")
        
        # 3. 专属提示词的内容（如果存在且不在grok、gpt5_only或gpt5_thinking_all模式下）
        if special_prompt_text and special_prompt_text.strip():
            sections.append(f"### 专属提示词（本题特有）:\n{special_prompt_text}")
        else:
            # 尝试从sql_prompts中获取
            prompt_content = self.sql_prompts.get(sql_id, "")
            if prompt_content and prompt_content.strip():
                sections.append(f"### 专属提示词（本题特有）:\n{prompt_content}")
        
        if not sections:
            return "无特定业务逻辑"
        
        return "\n\n".join(sections)
    
    def _load_learned_knowledge(self) -> str:
        """加载learned_knowledge.json的内容并格式化为字符串"""
        try:
            learned_knowledge_file = Path("data/learned_knowledge.json")
            if not learned_knowledge_file.exists():
                return ""
            
            with open(learned_knowledge_file, 'r', encoding='utf-8') as f:
                learned_data = json.load(f)
            
            if not learned_data:
                return ""
            
            # 格式化learned_knowledge.json的内容
            formatted_sections = []
            for item in learned_data:
                if isinstance(item, dict):
                    category_name = item.get("分类名称", "未知分类")
                    content = item.get("内容", {})
                    
                    # 格式化内容
                    content_str = self._format_knowledge_content(content)
                    if content_str:
                        formatted_sections.append(f"#### {category_name}:\n{content_str}")
            
            return "\n\n".join(formatted_sections) if formatted_sections else ""
        except Exception as e:
            print(f"加载 learned_knowledge.json 失败：{e}")
            return ""
    
    def _format_knowledge_content(self, content: Any) -> str:
        """格式化知识内容为可读字符串"""
        if isinstance(content, dict):
            lines = []
            for key, value in content.items():
                if isinstance(value, (dict, list)):
                    formatted_value = self._format_knowledge_content(value)
                    lines.append(f"{key}: {formatted_value}")
                else:
                    lines.append(f"{key}: {value}")
            return "\n".join(lines)
        elif isinstance(content, list):
            lines = []
            for item in content:
                if isinstance(item, (dict, list)):
                    formatted_item = self._format_knowledge_content(item)
                    lines.append(f"- {formatted_item}")
                else:
                    lines.append(f"- {item}")
            return "\n".join(lines)
        else:
            return str(content)

    def _format_execution_error(self, sql: str, error_msg: str) -> str:
        """组合执行错误信息，提供给下一轮模型"""
        sql_snippet = (sql or "").strip()
        sql_snippet = " ".join(sql_snippet.split())
        if len(sql_snippet) > 500:
            sql_snippet = sql_snippet[:500] + "..."
        return f"执行SQL失败: {error_msg}\n失败SQL片段:\n{sql_snippet or 'SQL内容为空'}"

    def _execute_sql_directly(self, sql: str, sql_id: str) -> Dict[str, Any]:
        """
        直接执行单个SQL语句并返回结果（不重试，报错直接记录）
        
        使用 tools/sql_exe.py 中的函数进行数据处理：
        - normalize_numbers_in_result: 标准化数字格式
        - DecimalEncoder: 处理Decimal和日期类型
        
        Args:
            sql: 要执行的SQL语句
            sql_id: 题目ID
            
        Returns:
            包含status、result或error_message的字典
        """
        conn = None
        sql_executor = execute_sql_with_pymysql()
        
        # 打印实际要执行的SQL（完整版本，用于调试）
        print(f"\n实际传给数据库的 SQL:")
        print("=" * 80)
        print(sql)
        print("=" * 80)
        print(f"SQL 长度：{len(sql)} 字符")
        print(f"SQL 行数：{len(sql.split(chr(10)))} 行")
        
        # 检查SQL中是否有可疑的字符或格式问题
        if "''" in sql:
            empty_quote_pos = sql.find("''")
            line_num = sql[:empty_quote_pos].count('\n') + 1
            print(f"警告：SQL 中包含空引号对 (''), 可能在 line {line_num}附近")
        if sql.count("'") % 2 != 0:
            print(f"警告：SQL 中的单引号数量为奇数，可能存在引号不匹配问题")
        
        try:
            # 连接数据库
            conn = pymysql.connect(**DB_CONFIG)
            cursor = conn.cursor(pymysql.cursors.DictCursor)
            
            # 执行SQL
            cursor.execute(sql)
            query_result = cursor.fetchall()
            
            # 使用sql_exe.py中的函数处理结果
            normalized_result = sql_executor.normalize_numbers_in_result(query_result)
            
            # 返回成功结果
            return {
                "status": "success",
                "result": normalized_result
            }
            
        except pymysql.Error as e:
            # 报错直接记录，不重试
            error_message = str(e)
            print(f"SQL 执行出错：{error_message}")
            return {
                "status": "error",
                "result": [],
                "error_message": error_message
            }
        except Exception as e:
            # 处理其他异常
            error_message = str(e)
            print(f"执行 SQL 时发生异常：{error_message}")
            return {
                "status": "error",
                "result": [],
                "error_message": error_message
            }
        finally:
            if conn:
                conn.close()

    def _validate_prompt(self, prompt: str, sql_id: str, table_list: List[str], 
                        has_special_prompt: bool, question: str = "", previous_error: str = None):
        """
        简单显示提示词预览，每个章节显示20行
        """
        print("\n" + "=" * 80)
        print("提示词预览（每个章节显示 20 行）")
        print("=" * 80)
        
        # 按章节分割提示词
        sections = []
        current_section = None
        section_lines = []
        
        for line in prompt.split('\n'):
            if line.strip().startswith('##'):
                # 保存上一个章节
                if current_section and section_lines:
                    sections.append((current_section, section_lines))
                # 开始新章节
                current_section = line.strip()
                section_lines = []
            elif current_section:
                # 收集章节内容
                if line.strip():  # 只收集非空行
                    section_lines.append(line.strip())
        
        # 保存最后一个章节
        if current_section and section_lines:
            sections.append((current_section, section_lines))
        
        # 显示所有章节（每个章节最多20行）
        total_lines_shown = 0
        total_lines_omitted = 0
        
        for section_title, lines in sections:
            print(f"\n{section_title}")
            
            # 显示前20行
            for line in lines[:20]:
                print(f"  {line}")
            
            # 统计行数
            lines_shown = min(len(lines), 20)
            total_lines_shown += lines_shown
            
            if len(lines) > 20:
                omitted = len(lines) - 20
                total_lines_omitted += omitted
                print(f"  ... (还有 {omitted} 行内容被折叠)")
            else:
                print(f"  (共 {len(lines)} 行，已全部显示)")
        
        print(f"\n提示词总长度：{len(prompt)} 字符")
        print(f"显示行数：{total_lines_shown} 行")
        if total_lines_omitted > 0:
            print(f"折叠行数：{total_lines_omitted} 行")
        print("=" * 80 + "\n")

    def _save_debug_record(self, sql_id: str, debug_record: Dict[str, Any]):
        """保存调试记录到文件"""
        output_file = self.debug_output_dir / f"{sql_id}_debug.json"

        with open(output_file, 'w', encoding='utf-8') as f:
            # 使用DecimalEncoder处理Decimal和日期类型
            json.dump(debug_record, f, ensure_ascii=False, indent=2, cls=DecimalEncoder)

    def debug_multiple_questions(self, sql_ids: List[str], max_retries: int = 3):
        """调试多个题目"""
        print(f"开始调试 {len(sql_ids)} 个题目")
        print("=" * 80)

        results = []
        for i, sql_id in enumerate(sql_ids, 1):
            print(f"\n进度：{i}/{len(sql_ids)}")
            result = self.debug_single_question(sql_id, max_retries)
            results.append(result)

            # 每处理5个题目保存一次笔记本
            if i % 5 == 0 and hasattr(self.system, 'notebook') and self.system.notebook:
                self.system.notebook.save_knowledge_base()
                print("笔记本已保存")

        # 最终保存笔记本
        if hasattr(self.system, 'notebook') and self.system.notebook:
            self.system.notebook.save_knowledge_base()

        # 生成汇总报告
        self._generate_summary_report(results)

        return results

    def _is_sql_too_simple(self, sql: str) -> bool:
        """检查SQL是否过于简单"""
        sql_upper = sql.upper().strip()

        # 过于简单的SQL模式
        simple_patterns = [
            "SELECT 1",
            "SELECT *",
            "SELECT NOW()",
            "SELECT COUNT(*)",
            "SELECT 1 FROM DUAL"
        ]

        return any(pattern in sql_upper for pattern in simple_patterns) and len(sql) < 100

    def _generate_summary_report(self, results: List[Dict[str, Any]]):
        """生成调试汇总报告"""
        summary = {
            "total_questions": len(results),
            "successful": len([r for r in results if r.get('status') == 'success']),
            "failed": len([r for r in results if r.get('status') == 'failed']),
            "total_attempts": sum(r.get('total_attempts', 0) for r in results),
            "average_attempts": sum(r.get('total_attempts', 0) for r in results) / len(results) if results else 0,
            "total_duration": sum(r.get('duration_seconds', 0) for r in results),
            "questions": []
        }

        for result in results:
            summary["questions"].append({
                "sql_id": result["sql_id"],
                "status": result.get("status", "unknown"),
                "attempts": result.get("total_attempts", 0),
                "duration": result.get("duration_seconds", 0),
                "records_returned": len(result.get("final_result", {}).get("result", [])) if result.get(
                    "final_result") else 0
            })

        # 保存汇总报告
        summary_file = self.debug_output_dir / "debug_summary.json"
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

        print(f"\n调试汇总报告:")
        print(f"   总题目数: {summary['total_questions']}")
        print(f"   成功数: {summary['successful']}")
        print(f"   失败数: {summary['failed']}")
        print(f"   总尝试次数: {summary['total_attempts']}")
        print(f"   平均尝试次数: {summary['average_attempts']:.2f}")
        print(f"   总耗时: {summary['total_duration']:.2f}秒")
        print(f"   汇总报告已保存到: {summary_file}")