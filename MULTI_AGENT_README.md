# 多智能体系统使用说明

## 概述

本项目现在支持**多智能体模式**，使用 DeepSeek + GPT-5.1 Codex 的组合来完成 Text2SQL 任务。

### 工作流程

```
原始问题 
  ↓
[DeepSeek] 分析和优化问题，生成清晰的问题描述
  ↓
[GPT-5.1 Codex] 基于优化后的问题生成SQL
  ↓
执行SQL并返回结果
```

## 配置

### 1. API 密钥配置

```python
DEEPSEEK_API_KEY = "your-deepseek-key"
GPT5_API_KEY = "your-gpt5-key"
GPT5_BASE_URL = "https://api.apiyi.com/v1"
```

### 2. 使用方式

#### 方式1: 通过 debug_cli.py（推荐）

运行调试工具时，系统会询问选择何种模式：

```bash
python debug_cli.py
```

选择：
- `1` 或直接回车：使用多智能体模式（DeepSeek + GPT-5.1 Codex）
- `2`：使用单智能体模式（仅 DeepSeek）
- `3`：使用 claude-sonnet-4-5-20250929-thinking-all 直连模式（不经过 DeepSeek）

#### 方式2: 直接在代码中使用

```python
from debug_system import DebugText2SQLSystem

# 启用多智能体模式（默认）
debug_system = DebugText2SQLSystem(mode="multi_agent")

# 仅使用DeepSeek
debug_system = DebugText2SQLSystem(mode="deepseek_only")

# 仅使用claude-sonnet-4-5-20250929-thinking-all
debug_system = DebugText2SQLSystem(mode="gpt5_only")

# 调试单个题目
result = debug_system.debug_single_question("sql_1")
```

## GPT-5.1 Codex 特性

### 1. 推理力度控制

支持三种推理模式：

- `"none"`: 无推理模式 - 最快速度，最低成本（适合简单查询）
- `"low"`: 低推理模式 - 平衡速度与质量（适合一般查询）
- `"high"`: 高推理模式 - 最高质量，深度思考（适合复杂查询，**默认使用**）

### 2. 扩展缓存（降低成本90%）

系统默认启用24小时提示缓存：

- 系统提示词会被缓存24小时
- 缓存命中可节省90%输入Token费用
- 结合API易平台的8折优惠，有效成本可降至官方定价的72%左右

### 3. Function Calling 支持

GPT-5.1 Codex 支持 Function Calling，可以：
- 使用代码补丁工具 (`apply_patch`)
- 使用 Shell 工具 (`shell`)

当前版本已预留接口，可根据需要启用。

## 代码结构

```
core/
├── llm_client.py          # DeepSeek客户端
├── gpt5_client.py         # GPT-5.1 Codex客户端（新增）
└── multi_agent.py         # 多智能体协调器（新增）

debug_system.py            # 调试系统（已支持多智能体模式）
debug_cli.py               # 命令行工具（已支持模式选择）
```

## 性能优化建议

1. **启用缓存**: 系统默认启用24小时缓存，可大幅降低成本
2. **推理模式选择**: 
   - 简单查询可使用 `reasoning_effort="low"`
   - 复杂查询使用 `reasoning_effort="high"`（默认）
3. **批量处理**: 批量处理时，系统提示词会被缓存，后续题目成本更低

## 调试信息

多智能体模式下，调试记录会包含：

```json
{
  "multi_agent_mode": true,
  "deepseek_result": {
    "thinking_process": "...",
    "full_response": "..."
  },
  "gpt5_result": {
    "thinking_process": "...",
    "pure_sql": "...",
    "reasoning_effort": "high"
  }
}
```

## 故障排查

### 问题1: GPT-5.1 API调用失败

检查：
1. `config/api_keys.py` 中的 `GPT5_API_KEY` 是否正确
2. `GPT5_BASE_URL` 是否正确（默认：`https://api.apiyi.com/v1`）
3. 网络连接是否正常

### 问题2: 多智能体模式未启用

确保：
1. `DebugText2SQLSystem(use_multi_agent=True)` 参数正确
2. `core/multi_agent.py` 和 `core/gpt5_client.py` 文件存在

### 问题3: 成本过高

优化建议：
1. 确保 `enable_cache=True`（默认已启用）
2. 对于简单查询，考虑使用 `reasoning_effort="low"`
3. 批量处理时，系统提示词会被缓存，后续题目成本更低

## 示例

### 示例1: 使用多智能体模式调试单个题目

```python
from debug_system import DebugText2SQLSystem

# 创建调试系统（启用多智能体）
debug_system = DebugText2SQLSystem(use_multi_agent=True)

# 调试题目
result = debug_system.debug_single_question("sql_1", max_retries=3)

# 查看结果
print(f"状态: {result['status']}")
print(f"SQL: {result['final_sql']}")
```

> 说明：系统不再自动执行 SQL，`result["final_result"]["result"]` 为空数组，需手动复制 SQL 到你的终端或其他数据库工具中执行。

### 示例2: 批量调试

```python
# 使用debug_cli.py
python debug_cli.py

# 选择模式后，使用命令：
debug_range 1 10  # 调试sql_1到sql_10
debug_all         # 调试所有题目
```

## 注意事项

1. **API成本**: GPT-5.1 Codex 使用高推理模式时成本较高，建议启用缓存
2. **网络延迟**: 多智能体模式需要调用两个API，总耗时可能略长
3. **向后兼容**: 单智能体模式仍然可用，不影响现有功能

