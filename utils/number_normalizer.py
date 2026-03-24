"""数字标准化工具"""

from decimal import Decimal
from typing import List, Dict, Any


def normalize_numbers(result_list: List[Dict]) -> List[Dict]:
    """标准化数字格式"""
    def normalize_value(value):
        if isinstance(value, float):
            return int(value) if value.is_integer() else round(value, 2)
        if isinstance(value, Decimal):
            return float(round(value, 2))
        return value

    return [
        {key: normalize_value(value) for key, value in row.items()}
        for row in result_list
    ]