"""提示词配置管理"""

import json
from pathlib import Path
from typing import Dict, Any


class PromptConfig:
    """提示词配置类"""

    def __init__(self, config_path: str = 'config/sql_prompts.json'):
        self.config_path = Path(config_path)
        self._ensure_config_exists()

    def _ensure_config_exists(self):
        """确保配置文件存在"""
        if not self.config_path.exists():
            default_config = {
                "sql_generation_prompt": self._get_default_prompt(),
                "chat_prompt": self._get_default_chat_prompt()
            }
            self.config_path.parent.mkdir(exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, ensure_ascii=False, indent=2)

    def _get_default_prompt(self) -> str:
        """获取默认SQL生成提示词"""
        return """请为以下问题生成准确的StarRocks SQL查询：

## 重要注意事项:
1. 当查询涉及多个表时，请使用表别名来避免列名歧义
2. 表dws_mgamejp_login_user_activity_di的日期列dtstatdate范围是20250530至20250724
3. 表dim_vplayerid_vies_df的日期列dtstatdate固定为20250724
4. 确保在WHERE条件中正确指定每个列所属的表
5. 使用有意义的表别名，如a、b、c等
6. 在生成SQL前，请仔细检查所有表和字段名是否正确

## 问题:
{question}

## 表结构信息:
{table_schemas}

## 特定业务逻辑和条件（必须应用）:
{knowledge}

## 通用业务知识:
{business_knowledge}

## 输出要求:
- 必须应用上面提供的业务逻辑和条件
- 多表查询时一定要使用表别名
- 只输出SQL语句，不要解释
- 使用正确的日期格式
- 确保SQL语法正确

请生成SQL:"""

    def _get_default_chat_prompt(self) -> str:
        """获取默认对话提示词"""
        return """你是一个StarRocks SQL专家，请根据数据库信息和业务知识回答用户问题。"""

    def get_prompt(self, prompt_type: str) -> str:
        """获取指定类型的提示词"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                prompts = json.load(f)
                return prompts.get(prompt_type, '')
        except Exception as e:
            print(f"无法加载提示词配置：{e}")
            return ''

    def update_prompt(self, prompt_type: str, new_prompt: str):
        """更新提示词"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                prompts = json.load(f)

            prompts[prompt_type] = new_prompt

            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(prompts, f, ensure_ascii=False, indent=2)

            return True
        except Exception as e:
            print(f"更新提示词失败：{e}")
            return False