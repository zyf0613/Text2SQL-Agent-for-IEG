"""
从 golden_sql.json 学习知识
分两步：
1. 先批量生成所有题目的 JSON 文件（使用 debug_system）
2. 再读取 JSON 文件与正确答案比对，提取知识并保存到 learned_knowledge.json
"""

import json
import re
import time
import sys
import argparse
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime

from debug_system import DebugText2SQLSystem
from learning.pattern_extractor import PatternExtractor


class GoldenSQLLearner:
    """从 golden_sql 学习知识的学习器"""
    
    def __init__(self, golden_sql_path: str = "data/golden_sql.json", 
                 learned_knowledge_path: str = "data/learned_knowledge.json",
                 debug_output_dir: str = "debug_results"):
        self.golden_sql_path = Path(golden_sql_path)
        self.learned_knowledge_path = Path(learned_knowledge_path)
        self.debug_output_dir = Path(debug_output_dir)
        self.pattern_extractor = PatternExtractor()
        
        # 初始化调试系统（使用 deepseek_only 模式）
        print("初始化调试系统（DeepSeek 模式）...")
        self.debug_system = DebugText2SQLSystem(mode="deepseek_only", debug_output_dir=str(debug_output_dir))
        
        # 加载 golden_sql
        self.golden_examples = self._load_golden_sql()
        
        # 加载现有的 learned_knowledge
        self.existing_knowledge = self._load_existing_knowledge()
        
    def _load_golden_sql(self) -> List[Dict[str, Any]]:
        """加载 golden_sql.json"""
        try:
            with open(self.golden_sql_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                print(f"加载了 {len(data)} 条 golden_sql 示例")
                return data
        except Exception as e:
            print(f"无法加载 golden_sql.json: {e}")
            return []
    
    def _load_existing_knowledge(self) -> List[Dict[str, Any]]:
        """加载现有的 learned_knowledge.json"""
        try:
            if self.learned_knowledge_path.exists():
                with open(self.learned_knowledge_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # 过滤出业务知识文档（有"分类名称"的）
                    business_knowledge = [item for item in data if isinstance(item, dict) and "分类名称" in item]
                    print(f"加载了 {len(business_knowledge)} 条现有业务知识")
                    return business_knowledge
            return []
        except Exception as e:
            print(f"无法加载 learned_knowledge.json: {e}")
            return []
    
    def generate_sql_interactive(self):
        """交互式生成 SQL（让用户选择要生成哪个题目）"""
        if not self.golden_examples:
            print("没有可学习的 golden_sql 示例")
            return
        
        print(f"\n{'=' * 80}")
        print("交互式生成 SQL")
        print(f"{'=' * 80}\n")
        
        # 显示所有题目列表
        print("可用题目列表：")
        for idx, example in enumerate(self.golden_examples, 1):
            sql_id = example.get('sql_id', f'golden_{idx}')
            question = example.get('question', '')[:50]
            json_file = self.debug_output_dir / f"{sql_id}_debug.json"
            exists = "✓" if json_file.exists() else " "
            print(f"  {exists} [{idx:2d}] {sql_id}: {question}...")
        
        print("\n" + "=" * 80)
        print(" 使用说明：")
        print("  - 输入题目编号（如：1, 3, 5）生成单个题目")
        print("  - 输入范围（如：1-5）生成多个题目")
        print("  - 输入 all 生成所有题目")
        print("  - 输入 exit 退出")
        print("=" * 80 + "\n")
        
        while True:
            try:
                user_input = input("请输入要生成的题目（编号/范围/all/exit）: ").strip()
                
                if user_input.lower() == 'exit':
                    print("退出生成模式")
                    break
                
                if user_input.lower() == 'all':
                    # 生成所有题目
                    selected_indices = list(range(1, len(self.golden_examples) + 1))
                elif '-' in user_input:
                    # 范围输入，如 1-5
                    parts = user_input.split('-')
                    if len(parts) == 2:
                        start = int(parts[0].strip())
                        end = int(parts[1].strip())
                        selected_indices = list(range(start, end + 1))
                    else:
                        print("无效的范围格式，请使用 开始 - 结束（如：1-5）")
                        continue
                else:
                    # 单个编号或多个编号（逗号分隔）
                    parts = user_input.split(',')
                    selected_indices = []
                    for part in parts:
                        try:
                            idx = int(part.strip())
                            selected_indices.append(idx)
                        except ValueError:
                            print(f"无效的编号：{part}")
                            continue
                
                # 验证索引范围
                valid_indices = [idx for idx in selected_indices if 1 <= idx <= len(self.golden_examples)]
                if not valid_indices:
                    print("没有有效的题目编号")
                    continue
                
                # 生成选中的题目
                print(f"\n{'=' * 80}")
                print(f"开始生成 {len(valid_indices)} 道题目...\n")
                for idx in valid_indices:
                    example = self.golden_examples[idx - 1]
                    sql_id = example.get('sql_id', f'golden_{idx}')
                    print(f"\n{'=' * 80}")
                    print(f"[{idx}/{len(self.golden_examples)}] 生成题目：{sql_id}")
                    print(f"{'=' * 80}")
                    
                    try:
                        self._generate_sql_file(example)
                        print(f"题目 {sql_id} 的 JSON 文件已生成")
                    except Exception as e:
                        print(f"题目 {sql_id} 生成失败：{e}")
                        import traceback
                        traceback.print_exc()
                
                print(f"\n完成！已生成 {len(valid_indices)} 道题目\n")
                
            except KeyboardInterrupt:
                print("\n\n用户中断，退出生成模式")
                break
            except Exception as e:
                print(f"发生错误：{e}")
                import traceback
                traceback.print_exc()
    
    def compare_and_extract_all(self) -> Dict[str, Any]:
        """比对所有已生成的 JSON 文件与正确答案，提取知识"""
        if not self.golden_examples:
            print("没有可学习的 golden_sql 示例")
            return {}
        
        print(f"\n{'=' * 80}")
        print("比对 JSON 文件与正确答案，提取知识")
        print(f"{'=' * 80}\n")
        
        learning_results = {
            "total": 0,
            "success": 0,
            "failed": 0,
            "learned_knowledge": []
        }
        
        all_learned_knowledge = []
        
        for idx, example in enumerate(self.golden_examples, 1):
            sql_id = example.get('sql_id', f'golden_{idx}')
            json_file = self.debug_output_dir / f"{sql_id}_debug.json"
            
            # 只处理已存在的 JSON 文件
            if not json_file.exists():
                print(f"[{idx}/{len(self.golden_examples)}] 题目 {sql_id} 的 JSON 文件不存在，跳过")
                continue
            
            learning_results["total"] += 1
            print(f"\n[{idx}/{len(self.golden_examples)}] 比对题目：{sql_id}")
            
            try:
                learned_knowledge = self._compare_and_extract_knowledge(example)
                
                if learned_knowledge:
                    all_learned_knowledge.append(learned_knowledge)
                    learning_results["success"] += 1
                    print(f"题目 {sql_id} 知识提取完成")
                else:
                    learning_results["failed"] += 1
                    print(f"题目 {sql_id} 知识提取失败")
                    
            except Exception as e:
                learning_results["failed"] += 1
                print(f"题目 {sql_id} 比对出错：{e}")
                import traceback
                traceback.print_exc()
        
        # 保存学习到的知识
        if all_learned_knowledge:
            # 使用 DeepSeek 整理和凝练知识库
            print(f"\n{'=' * 80}")
            print("使用 DeepSeek 整理和凝练知识库...")
            print(f"{'=' * 80}\n")
            
            refined_knowledge = self._refine_knowledge_with_deepseek(all_learned_knowledge)
            
            if refined_knowledge:
                self._save_learned_knowledge(refined_knowledge)
                learning_results["learned_knowledge"] = refined_knowledge
                print(f"已保存 DeepSeek 整理后的知识库（{len(refined_knowledge)} 条）")
            else:
                # 如果整理失败，保存原始知识
                self._save_learned_knowledge(all_learned_knowledge)
                learning_results["learned_knowledge"] = all_learned_knowledge
                print(f"DeepSeek 整理失败，已保存原始知识（{len(all_learned_knowledge)} 条）")
        
        print(f"\n{'=' * 80}")
        print("比对总结:")
        print(f"   处理的题目数：{learning_results['total']}")
        print(f"   成功提取知识：{learning_results['success']}")
        print(f"   提取失败：{learning_results['failed']}")
        print(f"   提取知识项：{len(all_learned_knowledge)}")
        print(f"{'=' * 80}\n")
        
        return learning_results
    
    def _generate_sql_file(self, example: Dict[str, Any]):
        """生成单道题目的 JSON 文件（使用 debug_system）"""
        sql_id = example.get('sql_id', '')
        question = example.get('question', '')
        table_list = example.get('table_list', [])
        knowledge = example.get('knowledge', '')
        
        if not question:
            raise ValueError(f"题目 {sql_id} 缺少问题")
        
        # 将 golden_sql 题目添加到 competition_questions 中（临时）
        original_questions = self.debug_system.system.competition_questions.copy()
        
        try:
            # 添加临时题目
            self.debug_system.system.competition_questions[sql_id] = {
                'question': question,
                'table_list': table_list,
                'knowledge': knowledge
            }
            
            # 清除之前的会话历史，确保每次调用都是新的
            if hasattr(self.debug_system.system, 'conversation_history'):
                self.debug_system.system.conversation_history = []
            if hasattr(self.debug_system.system, 'retry_history'):
                self.debug_system.system.retry_history = []
            
            # 调用 debug_single_question 生成 JSON 文件
            self.debug_system.debug_single_question(sql_id, max_retries=1)
            
        finally:
            # 恢复原始题目
            self.debug_system.system.competition_questions = original_questions
    
    def _compare_and_extract_knowledge(self, example: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """读取 JSON 文件与正确答案比对，使用 DeepSeek 分析并提取知识"""
        sql_id = example.get('sql_id', '')
        question = example.get('question', '')
        golden_sql = example.get('sql', '')
        table_list = example.get('table_list', [])
        knowledge = example.get('knowledge', '')
        
        if not question or not golden_sql:
            print(f"题目 {sql_id} 缺少问题或 SQL")
            return None
                
        # 1. 读取生成的 JSON 文件
        json_file = self.debug_output_dir / f"{sql_id}_debug.json"
                
        if not json_file.exists():
            print(f"未找到生成的 JSON 文件：{json_file}")
            generated_sql = None
        else:
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    debug_data = json.load(f)
                
                # 提取生成的 SQL（从 final_sql 字段读取）
                generated_sql = debug_data.get("final_sql", "")
                
                # 如果 final_sql 为空，尝试从 attempts 中读取
                if not generated_sql:
                    attempts = debug_data.get("attempts", [])
                    if attempts:
                        for attempt in reversed(attempts):
                            generated_sql = attempt.get("generated_sql", "") or attempt.get("pure_sql", "")
                            if generated_sql:
                                break
                
                if generated_sql:
                    print(f"从 JSON 文件读取到生成的 SQL (长度：{len(generated_sql)} 字符)")
                else:
                    print(f"JSON 文件中未找到生成的 SQL")
                                
            except Exception as e:
                print(f"读取 JSON 文件失败：{e}")
                import traceback
                traceback.print_exc()
                generated_sql = None
        
        # 2. 使用 DeepSeek 分析生成的 SQL 和正确答案的差异
        print(f"\n使用 DeepSeek 分析 SQL 差异并提取知识...")
        learned_knowledge = self._analyze_with_deepseek(
            sql_id=sql_id,
            question=question,
            generated_sql=generated_sql,
            golden_sql=golden_sql,
            table_list=table_list,
            knowledge=knowledge
        )
        
        return learned_knowledge
    
    def _compare_sql(self, generated_sql: str, golden_sql: str) -> Dict[str, Any]:
        """比对生成的 SQL 与正确答案"""
        # 标准化 SQL（去除空白、注释等）
        def normalize_sql(sql: str) -> str:
            # 移除注释
            sql = re.sub(r'--.*?$', '', sql, flags=re.MULTILINE)
            sql = re.sub(r'/\*.*?\*/', '', sql, flags=re.DOTALL)
            # 标准化空白
            sql = re.sub(r'\s+', ' ', sql)
            # 标准化大小写
            sql = sql.upper()
            return sql.strip()
        
        normalized_generated = normalize_sql(generated_sql)
        normalized_golden = normalize_sql(golden_sql)
        
        # 计算相似度（简单的字符匹配）
        if normalized_generated == normalized_golden:
            similarity = 1.0
            match_status = "完全匹配"
        else:
            # 计算最长公共子序列相似度
            similarity = self._calculate_similarity(normalized_generated, normalized_golden)
            if similarity >= 0.9:
                match_status = "高度相似"
            elif similarity >= 0.7:
                match_status = "中等相似"
            elif similarity >= 0.5:
                match_status = "部分相似"
            else:
                match_status = "差异较大"
        
        return {
            "similarity": similarity,
            "match_status": match_status,
            "generated_sql": generated_sql,
            "golden_sql": golden_sql
        }
    
    def _calculate_similarity(self, str1: str, str2: str) -> float:
        """计算两个字符串的相似度（基于最长公共子序列）"""
        def lcs_length(s1: str, s2: str) -> int:
            m, n = len(s1), len(s2)
            dp = [[0] * (n + 1) for _ in range(m + 1)]
            for i in range(1, m + 1):
                for j in range(1, n + 1):
                    if s1[i-1] == s2[j-1]:
                        dp[i][j] = dp[i-1][j-1] + 1
                    else:
                        dp[i][j] = max(dp[i-1][j], dp[i][j-1])
            return dp[m][n]
        
        if not str1 or not str2:
            return 0.0
        
        lcs_len = lcs_length(str1, str2)
        max_len = max(len(str1), len(str2))
        return lcs_len / max_len if max_len > 0 else 0.0
    
    def _analyze_with_deepseek(self, sql_id: str, question: str, generated_sql: Optional[str],
                               golden_sql: str, table_list: List[str], knowledge: str) -> Optional[Dict[str, Any]]:
        """使用 DeepSeek 分析生成的 SQL 和正确答案，提取凝练的知识"""
        # 构建分析提示词
        analysis_prompt = f"""你是一名资深的 SQL 专家和知识工程师。请分析以下内容，提取出最凝练、最有效的 SQL 编写知识。

## 业务问题:
{question}

## 涉及的表:
{', '.join(table_list) if table_list else '未指定'}

## 业务知识:
{knowledge if knowledge else '无特定业务知识'}

## 正确答案（Golden SQL）:
``sql
{golden_sql}
```

## 模型生成的 SQL:
``sql
{generated_sql if generated_sql else '未生成SQL'}
```

## 你的任务:
请深入分析正确答案的 SQL 写法，提取出以下方面的知识：

1. **表关联模式**: 使用了哪些表？表之间是如何关联的？关联字段是什么？
2. **字段使用技巧**: 哪些字段是关键字段？字段的使用方式有什么特点？
3. **SQL 写法要点**: 使用了哪些 SQL 特性（子查询、UNION、窗口函数、CASE WHEN等）？为什么这样写？
4. **业务逻辑映射**: 业务需求是如何转化为 SQL 逻辑的？
5. **关键注意事项**: 有哪些容易出错的地方？需要注意什么？

如果模型生成的 SQL 与正确答案有差异，请分析：
- 差异在哪里？
- 为什么正确答案的写法更好？
- 从差异中可以学到什么？

请以 JSON 格式输出，格式如下：
{{
    "分类名称": "Golden SQL 学习知识 - {sql_id}",
    "内容": {{
        "题目": "...",
        "sql_id": "{sql_id}",
        "涉及表": [...],
        "核心知识点": {{
            "表关联模式": "...",
            "字段使用技巧": "...",
            "SQL写法要点": [...],
            "业务逻辑映射": "...",
            "关键注意事项": [...]
        }},
        "差异分析": "...（如果有差异）",
        "学习要点": "..."
    }}
}}

请确保输出的知识凝练、实用，能够帮助后续生成 SQL 时提高准确率。只输出 JSON，不要其他内容。"""

        try:
            # 调用 DeepSeek 分析
            print("   调用 DeepSeek API 进行分析...")
            llm_result = self.debug_system.system.llm.generate_sql_with_thinking(analysis_prompt)
                    
            if llm_result.get("status") != "success":
                print(f"   DeepSeek 分析失败：{llm_result.get('error_message', '未知错误')}")
                # 如果分析失败，使用备用方法
                return self._extract_knowledge_fallback(sql_id, question, golden_sql, table_list, knowledge, generated_sql)
                    
            # 从响应中提取 JSON
            response_text = llm_result.get("full_response", "")
            thinking = llm_result.get("thinking_process", "")
                    
            # 尝试从响应中提取 JSON
            learned_knowledge = self._extract_json_from_response(response_text)
                    
            if learned_knowledge:
                print("   DeepSeek 分析完成，已提取知识")
                return learned_knowledge
            else:
                print("   未能从 DeepSeek 响应中提取 JSON，使用备用方法")
                return self._extract_knowledge_fallback(sql_id, question, golden_sql, table_list, knowledge, generated_sql)
                        
        except Exception as e:
            print(f"   DeepSeek 分析出错：{e}")
            import traceback
            traceback.print_exc()
            # 使用备用方法
            return self._extract_knowledge_fallback(sql_id, question, golden_sql, table_list, knowledge, generated_sql)
    
    def _extract_json_from_response(self, response_text: str) -> Optional[Dict[str, Any]]:
        """从 DeepSeek 响应中提取 JSON"""
        import re
        
        # 尝试提取 JSON 代码块
        json_match = re.search(r'```json\s*(\{.*?\})\s*```', response_text, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # 尝试直接提取 JSON 对象
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
            else:
                return None
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            return None
    
    def _extract_knowledge_fallback(self, sql_id: str, question: str, golden_sql: str,
                                    table_list: List[str], knowledge: str, generated_sql: Optional[str]) -> Dict[str, Any]:
        """备用方法：使用代码提取知识（当 DeepSeek 分析失败时）"""
        print("   使用备用方法提取知识...")
        
        # 提取 SQL 模式
        patterns = self.pattern_extractor.extract_patterns(golden_sql, question)
        business_patterns = self.pattern_extractor.extract_business_patterns(question, golden_sql)
        
        # 提取表关联信息
        table_relationships = self._extract_table_relationships(golden_sql, table_list)
        
        # 提取字段使用方法
        field_usage = self._extract_field_usage(golden_sql, table_list)
        
        # 提取 SQL 写法模式
        sql_patterns = self._extract_sql_patterns(golden_sql)
        
        # 构建知识项
        learned_knowledge = {
            "分类名称": f"Golden SQL 学习知识 - {sql_id}",
            "内容": {
                "题目": question,
                "sql_id": sql_id,
                "涉及表": table_list,
                "业务知识": knowledge,
                "SQL模式": {
                    "问题类型": patterns.get("question_type", "未知"),
                    "JOIN类型": patterns.get("join_type", "未知"),
                    "聚合函数": patterns.get("aggregations", []),
                    "GROUP BY字段": patterns.get("group_by", []),
                    "ORDER BY字段": patterns.get("order_by", [])
                },
                "表关联关系": table_relationships,
                "字段使用方法": field_usage,
                "SQL写法要点": sql_patterns,
                "学习时间": datetime.now().isoformat()
            }
        }
        
        return learned_knowledge
    
    def _extract_knowledge_from_golden(self, sql_id: str, question: str, golden_sql: str,
                                      table_list: List[str], knowledge: str,
                                      comparison_result: Dict[str, Any]) -> Dict[str, Any]:
        """从正确答案中提取知识"""
        # 提取 SQL 模式
        patterns = self.pattern_extractor.extract_patterns(golden_sql, question)
        business_patterns = self.pattern_extractor.extract_business_patterns(question, golden_sql)
        
        # 提取表关联信息
        table_relationships = self._extract_table_relationships(golden_sql, table_list)
        
        # 提取字段使用方法
        field_usage = self._extract_field_usage(golden_sql, table_list)
        
        # 提取 SQL 写法模式
        sql_patterns = self._extract_sql_patterns(golden_sql)
        
        # 构建知识项
        learned_knowledge = {
            "分类名称": f"Golden SQL 学习知识 - {sql_id}",
            "内容": {
                "题目": question,
                "sql_id": sql_id,
                "涉及表": table_list,
                "业务知识": knowledge,
                "SQL模式": {
                    "问题类型": patterns.get("question_type", "未知"),
                    "JOIN类型": patterns.get("join_type", "未知"),
                    "聚合函数": patterns.get("aggregations", []),
                    "GROUP BY字段": patterns.get("group_by", []),
                    "ORDER BY字段": patterns.get("order_by", [])
                },
                "表关联关系": table_relationships,
                "字段使用方法": field_usage,
                "SQL写法要点": sql_patterns,
                "比对结果": {
                    "相似度": comparison_result.get("similarity", 0.0),
                    "匹配状态": comparison_result.get("match_status", "未知")
                },
                "学习时间": datetime.now().isoformat()
            }
        }
        
        return learned_knowledge
    
    def _extract_table_relationships(self, sql: str, table_list: List[str]) -> Dict[str, Any]:
        """提取表关联关系"""
        relationships = {
            "使用的表": [],
            "JOIN关系": [],
            "关联字段": []
        }
        
        # 提取所有表名
        sql_upper = sql.upper()
        for table in table_list:
            if table.upper() in sql_upper:
                relationships["使用的表"].append(table)
        
        # 提取 JOIN 关系
        join_pattern = re.compile(r'(\w+)\s+(?:LEFT|RIGHT|INNER|FULL)?\s*JOIN\s+(\w+)\s+ON\s+([^;]+)', re.IGNORECASE)
        joins = join_pattern.findall(sql)
        for join in joins:
            relationships["JOIN关系"].append({
                "左表": join[0],
                "右表": join[1],
                "关联条件": join[2].strip()
            })
        
        # 提取关联字段（从 JOIN ON 条件中）
        for join in joins:
            on_condition = join[2]
            # 提取字段对
            field_pairs = re.findall(r'(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)', on_condition, re.IGNORECASE)
            for pair in field_pairs:
                relationships["关联字段"].append({
                    "左表字段": f"{pair[0]}.{pair[1]}",
                    "右表字段": f"{pair[2]}.{pair[3]}"
                })
        
        return relationships
    
    def _extract_field_usage(self, sql: str, table_list: List[str]) -> Dict[str, Any]:
        """提取字段使用方法"""
        usage = {
            "SELECT字段": [],
            "WHERE条件字段": [],
            "GROUP BY字段": [],
            "ORDER BY字段": [],
            "聚合字段": []
        }
        
        # 提取 SELECT 字段
        select_pattern = re.compile(r'SELECT\s+(.*?)\s+FROM', re.IGNORECASE | re.DOTALL)
        select_match = select_pattern.search(sql)
        if select_match:
            select_clause = select_match.group(1)
            # 简单提取字段名（可以改进）
            fields = re.findall(r'\b(\w+\.\w+|\w+)\b', select_clause)
            usage["SELECT字段"] = list(set(fields))
        
        # 提取 WHERE 条件字段
        where_pattern = re.compile(r'WHERE\s+(.*?)(?:\s+GROUP\s+BY|\s+ORDER\s+BY|\s*$)', re.IGNORECASE | re.DOTALL)
        where_match = where_pattern.search(sql)
        if where_match:
            where_clause = where_match.group(1)
            fields = re.findall(r'\b(\w+\.\w+|\w+)\b', where_clause)
            usage["WHERE条件字段"] = list(set(fields))
        
        # 提取聚合函数
        agg_pattern = re.compile(r'(SUM|COUNT|AVG|MAX|MIN)\s*\([^)]*\)', re.IGNORECASE)
        agg_matches = agg_pattern.findall(sql)
        usage["聚合字段"] = list(set(agg_matches))
        
        return usage
    
    def _extract_sql_patterns(self, sql: str) -> List[str]:
        """提取 SQL 写法要点"""
        patterns = []
        
        sql_upper = sql.upper()
        
        # 检查是否使用子查询
        if re.search(r'\(\s*SELECT', sql, re.IGNORECASE):
            patterns.append("使用了子查询")
        
        # 检查是否使用 UNION
        if 'UNION' in sql_upper:
            patterns.append("使用了 UNION 合并多个查询")
        
        # 检查是否使用窗口函数
        if re.search(r'OVER\s*\(', sql, re.IGNORECASE):
            patterns.append("使用了窗口函数")
        
        # 检查是否使用 CASE WHEN
        if 'CASE' in sql_upper and 'WHEN' in sql_upper:
            patterns.append("使用了 CASE WHEN 条件判断")
        
        # 检查是否使用日期函数
        if re.search(r'DATEDIFF|DATE_ADD|SUBSTR.*DATE|TO_DATE', sql_upper):
            patterns.append("使用了日期处理函数")
        
        # 检查是否使用字符串函数
        if re.search(r'LIKE|CONCAT|SUBSTR', sql_upper):
            patterns.append("使用了字符串处理函数")
        
        # 检查是否使用别名
        if re.search(r'\bAS\s+\w+', sql_upper):
            patterns.append("使用了表别名和字段别名")
        
        return patterns
    
    def _refine_knowledge_with_deepseek(self, learned_knowledge_list: List[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
        """使用 DeepSeek 整理和凝练所有提取的知识"""
        if not learned_knowledge_list:
            return None
        
        # 构建整理提示词
        knowledge_summary = json.dumps(learned_knowledge_list, ensure_ascii=False, indent=2)
        
        refine_prompt = f"""你是一名资深的 SQL 知识工程师。请整理和凝练以下从 Golden SQL 中提取的知识，生成一份最有效、最凝练的知识库。

## 原始提取的知识:
{knowledge_summary[:20000]}  # 限制长度避免超出token限制

## 你的任务:
1. **去重和合并**: 合并相似的知识项，去除冗余信息
2. **凝练表达**: 将知识表达得更加简洁、清晰、实用
3. **分类整理**: 按照知识类型（表关联、字段使用、SQL写法、业务逻辑等）进行分类
4. **提取精华**: 只保留最核心、最有价值的知识点
5. **结构化输出**: 确保输出格式清晰，便于后续使用

请输出整理后的知识库，格式为 JSON 数组，每个元素包含：
- "分类名称": 知识的分类
- "内容": 凝练后的知识内容

只输出 JSON，不要其他内容。确保输出的知识库比原始知识更凝练、更有效。"""

        try:
            print("   调用 DeepSeek API 整理知识库...")
            llm_result = self.debug_system.system.llm.generate_sql_with_thinking(refine_prompt)
                    
            if llm_result.get("status") != "success":
                print(f"   DeepSeek 整理失败：{llm_result.get('error_message', '未知错误')}")
                return None
                    
            # 从响应中提取 JSON
            response_text = llm_result.get("full_response", "")
            refined_knowledge = self._extract_json_from_response(response_text)
                    
            if refined_knowledge and isinstance(refined_knowledge, list):
                print(f"   DeepSeek 整理完成，从 {len(learned_knowledge_list)} 条原始知识整理为 {len(refined_knowledge)} 条凝练知识")
                return refined_knowledge
            elif refined_knowledge and isinstance(refined_knowledge, dict):
                # 如果返回的是单个对象，转换为列表
                return [refined_knowledge]
            else:
                print("   未能从 DeepSeek 响应中提取有效的知识库")
                return None
                        
        except Exception as e:
            print(f"   DeepSeek 整理出错：{e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _save_learned_knowledge(self, learned_knowledge_list: List[Dict[str, Any]]):
        """保存学习到的知识到 learned_knowledge.json"""
        try:
            # 合并现有业务知识和新学习到的知识
            all_knowledge = self.existing_knowledge.copy()
            all_knowledge.extend(learned_knowledge_list)
            
            # 保存到文件
            with open(self.learned_knowledge_path, 'w', encoding='utf-8') as f:
                json.dump(all_knowledge, f, ensure_ascii=False, indent=2)
            
            print(f"\n已保存 {len(learned_knowledge_list)} 条学习到的知识到 {self.learned_knowledge_path}")
                    
        except Exception as e:
            print(f"保存知识时出错：{e}")
            import traceback
            traceback.print_exc()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='从 golden_sql.json 学习知识')
    parser.add_argument('mode', choices=['generate', 'compare'], 
                       help='运行模式: generate=交互式生成SQL, compare=比对并提取知识')
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("Golden SQL 学习系统")
    print("=" * 80)
    
    learner = GoldenSQLLearner()
    
    if args.mode == 'generate':
        print("\n模式：交互式生成 SQL")
        print("=" * 80)
        learner.generate_sql_interactive()
    elif args.mode == 'compare':
        print("\n模式：比对并提取知识")
        print("=" * 80)
        print("\n本功能将：")
        print("1. 读取已生成的 JSON 文件")
        print("2. 与正确答案比对，分析差异")
        print("3. 提取知识（表关联、字段使用、SQL模式等）")
        print("4. 保存到 data/learned_knowledge.json")
        print("\n" + "=" * 80 + "\n")
        
        results = learner.compare_and_extract_all()
                
        print("\n比对完成！")
        print(f"   成功提取知识：{results.get('success', 0)} 道题")
        print(f"   提取知识项：{len(results.get('learned_knowledge', []))} 条")
        print("\n提示：提取的知识已保存到 data/learned_knowledge.json")
        print("   这些知识将在后续生成 SQL 时自动提供给大模型，提高准确率")


if __name__ == "__main__":
    main()

