# Text2SQL 项目

智能Text2SQL系统，用于将自然语言问题转换为StarRocks SQL查询。

## 项目结构

```
project/
├── debug_system.py              # 调试系统核心（主要使用）
├── debug_cli.py                 # 调试命令行工具（主要使用）
├── merge_json.py                # 合并调试结果JSON文件（主要使用）
├── requirements.txt             # 依赖包
│
├── config/                      # 配置文件目录
│   ├── __init__.py
│   ├── database.py              # 数据库配置
│   ├── api_keys.py              # API密钥配置
│   ├── prompts.py               # 提示词配置管理
│   ├── sql_prompts.json        # 通用提示词配置
│   └── error_patterns.json     # 错误模式配置
│
├── core/                        # 核心业务逻辑
│   ├── __init__.py
│   ├── system.py                # 主系统类
│   ├── validator.py             # 表结构验证器
│   ├── prompt_manager.py        # 提示词管理器
│   ├── llm_client.py            # 大模型客户端
│   ├── sql_executor.py          # SQL执行器
│   └── command_handler.py       # 命令处理器
│
├── models/                      # 数据模型
│   ├── __init__.py
│   ├── database.py              # 数据库相关模型
│   └── conversation.py          # 会话相关模型
│
├── utils/                       # 工具函数
│   ├── __init__.py
│   ├── sql_parser.py            # SQL解析工具
│   ├── number_normalizer.py     # 数字标准化
│   └── logger.py                # 日志配置
│
├── data/                        # 数据文件
│   ├── __init__.py
│   ├── schema.json              # 表结构
│   ├── common_knowledge.md      # 业务知识
│   ├── golden_sql.json          # 标准SQL答案
│   └── learned_knowledge.json   # 学习到的知识
│
├── learning/                    # 学习模块
│   ├── __init__.py
│   ├── notebook.py              # 智能笔记本核心
│   ├── pattern_extractor.py     # 模式提取器
│   ├── knowledge_base.py        # 知识库管理
│   └── similarity_matcher.py    # 相似度匹配
│
├── prepared_data/               # 预处理数据
│   ├── __init__.py
│   └── competition_questions.json  # 比赛题目
│
├── debug_results/               # 调试结果输出目录
│   └── sql_*_debug.json         # 各题目的调试结果
│
├── sql_prompts.json             # 每道题的专属提示词（按sql_id组织）
├── insert_sql.json              # 表数据内容
└── dataset_exe_result.json      # 最终合并的结果文件
```

## 主要使用流程

### 1. 调试单个或批量题目

使用 `debug_cli.py` 进行交互式调试：

```bash
python debug_cli.py
```

启动后可选择四种运行模式：

1. **grok-code-fast-1-0825 直连模式（默认）**：直接使用 grok-code-fast-1-0825 模型生成 SQL（使用 Gemini API）
2. **深度调试模式**：仅使用 DeepSeek，便于快速调试
3. **gemini-3-pro-preview-thinking 直连模式**：直接使用 Gemini 3 Pro 模型生成 SQL
4. **gpt-5.2-codex-xhigh 直连模式**：直接使用 gpt-5.2-codex-xhigh 模型生成 SQL（使用 Gemini API）

> **注意**：系统现在会自动执行生成的SQL 并保存结果。
> 生成的 SQL 会立即在连接的数据库中执行，执行结果会写入 `debug_results/sql_xxx_debug.json` 的 `final_result` 字段中。  
> 如果执行出错，会直接记录错误信息，不会重试，然后继续处理下一个题目。

可用命令：
- `debug <id>` - 调试单个题目（可直接输入数字，如：`debug 1` 或 `debug sql_1`）
- `debug_multi <id1> <id2> ...` - 调试多个指定题目（可直接输入数字，如：`debug_multi 1 5 10`）
- `debug_all` - 调试所有题目
- `list` - 列出所有题目
- `exit` - 退出

### 2. 从 Golden SQL 学习知识

使用 `learn_from_golden_sql.py` 让 DeepSeek 学习经典例题：

```bash
python learn_from_golden_sql.py
```

这个脚本会：
1. 读取 `data/golden_sql.json` 中的15道经典例题
2. 让 DeepSeek 像处理普通问题一样，逐个生成 SQL
3. 与正确答案比对，分析差异
4. 提取知识（表关联、字段使用、SQL模式等）
5. 保存到 `data/learned_knowledge.json`

提取的知识包括：
- **SQL模式**：问题类型、JOIN类型、聚合函数等
- **表关联关系**：使用的表、JOIN关系、关联字段
- **字段使用方法**：SELECT字段、WHERE条件字段、GROUP BY字段等
- **SQL写法要点**：子查询、UNION、窗口函数、CASE WHEN等

这些知识会在后续生成 SQL 时自动提供给大模型，提高准确率。

### 3. 合并调试结果

使用 `merge_json.py` 合并所有调试结果：

```bash
# 使用默认路径（debug_results文件夹）
python merge_json.py

# 或指定输入文件夹和输出文件
python merge_json.py <input_folder> <output_file>
```

合并后的结果会保存到 `dataset_exe_result.json`，包含：
- `sql_id`: 题目ID
- `sql`: 生成的SQL语句
- `result`: SQL执行结果

## 核心组件说明

### DebugText2SQLSystem (debug_system.py)
- 调试版Text2SQL系统
- 支持加载专属提示词（`sql_prompts.json`）
- 支持加载表数据内容（`insert_sql.json`）
- 自动重试机制（最多3次）
- **自动执行SQL并保存结果**：生成SQL后自动在数据库中执行，使用 `tools/sql_exe.py` 中的函数处理结果
- 详细的调试日志输出

### DebugCLI (debug_cli.py)
- 命令行交互界面
- 支持单题调试、范围调试、全量调试
- 实时显示调试进度和结果

### GoldenSQLLearner (learn_from_golden_sql.py)
- 从 golden_sql.json 学习知识的学习器
- 让 DeepSeek 处理经典例题，与正确答案比对
- 提取表关联、字段使用、SQL模式等知识
- 自动保存到 learned_knowledge.json

### merge_json.py
- 合并所有调试结果JSON文件
- 按sql_id排序
- 提取关键信息（sql_id, sql, result）

## 配置文件说明

- `config/sql_prompts.json`: 通用SQL生成提示词配置
- `sql_prompts.json`: 每道题的专属提示词（字典格式，key为sql_id）
- `insert_sql.json`: 表数据内容，用于提供数据样例
- `config/database.py`: 数据库连接配置
- `config/api_keys.py`: API密钥配置

## 依赖安装

```bash
pip install -r requirements.txt
```

## 直接执行单个SQL语句

如果你只想执行单个SQL语句并查看结果，可以使用 `tools/execute_single_sql.py` 工具：

### 使用方法
```
python tools/execute_single_sql.py
```

脚本会：
1. **询问题号**：输入题号（如 `1` 或 `sql_1`）
2. **输入SQL**：输入要执行的SQL语句（可以多行），输入完成后按 `Ctrl+D` (Linux/Mac) 或 `Ctrl+Z` (Windows) 结束输入
3. **执行SQL**：自动连接数据库并执行SQL
4. **显示结果**：以表格格式显示结果（最多显示50行）
5. **自动保存**：自动将SQL和执行结果保存到 `debug_results/sql_xxx_debug.json` 文件中

### 功能特点
- 自动连接数据库（使用 `config/database.py` 中的配置）
- 使用 `tools/sql_exe.py` 中的函数进行数据处理（数字标准化、Decimal和日期类型转换）
- 以表格格式显示结果（最多显示50行）
- **自动保存**：默认将SQL和结果保存到对应题号的调试结果文件中
- 执行失败时直接显示错误信息，不重试

### 示例输出
```
================================================================================
SQL执行工具
================================================================================

请输入题号（如：1 或 sql_1）: 1
题号：sql_1

请输入要执行的 SQL 语句（可以多行，以分号结尾）：
提示：输入完成后按回车，然后按 Ctrl+D (Linux/Mac) 或 Ctrl+Z (Windows) 结束输入
SELECT * FROM table_name LIMIT 10;

正在连接数据库：127.0.0.1:9030/game_analysis
正在执行SQL...
SQL: SELECT * FROM table_name LIMIT 10;
SQL执行成功，返回 10 条记录
数据库连接已关闭

执行结果 (共 10 条记录):
================================================================================
col1                 | col2                 | col3                 
--------------------------------------------------------------------------------
value1               | value2               | value3               
...
================================================================================
结果已保存到：F:\bisai\final_for_student\project\debug_results\sql_1_debug.json
```

## SQL提取优化

系统已优化 SQL提取逻辑，能够自动清理模型响应中的思考过程标记，确保只提取纯净的 SQL 语句。

### 优化内容

1. **增强的 SQL提取函数** (`utils/sql_parser.py`):
   - 自动移除所有思考过程标记（<think> 等）
   - 移除分隔线（----------------------------------------）
   - 移除代码块标记（```）
   - 智能识别 SQL 关键字（SELECT、WITH、INSERT 等）
   - 保持多行 SQL 的格式

2. **改进的思考过程分离** (`core/llm_client.py`, `core/gpt5_client.py`):
   - 更准确地识别思考过程标记（中文、英文）
   - 更好地分离思考过程和 SQL 代码
   - 支持多种模型输出格式

3. **双重清理机制** (`debug_system.py`):
   - 在 LLM 客户端提取 SQL 时进行第一次清理
   - 在执行SQL 前再次使用 `extract_pure_sql` 进行清理
   - 确保最终执行的 SQL 完全纯净

### 支持的清理模式

系统能够处理以下格式的模型输出：
- 包含思考过程的输出
- 包含 XML 标签的输出（<think>、<think>等）
- 包含代码块标记的输出（```sql ... ```）
- 包含分隔线的输出（----------------------------------------）
- 混合格式的输出

## 注意事项

1. 确保数据库配置正确（`config/database.py`）
2. 确保API密钥配置正确（`config/api_keys.py`）
3. 调试结果会保存在 `debug_results/` 目录
4. 专属提示词文件（`sql_prompts.json`）按需添加，不是必需的
5. 如果遇到SQL提取问题，系统会自动进行多次清理尝试，确保SQL纯净
