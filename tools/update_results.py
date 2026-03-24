"""
辅助脚本：将手动跑数得到的结果回填到 debug_results 和 dataset_exe_result.json 中。

用法示例：
1. 从文件读取结果（JSON数组）：
   python tools/update_results.py --sql-id sql_44 --result-file run_result.json

2. 直接在命令行中指定 JSON 字符串（需注意转义）：
   python tools/update_results.py --sql-id sql_44 --result-json '[{"col":1}]'

3. 从控制台粘贴 JSON（按 Ctrl+D / Ctrl+Z 结束）：
   python tools/update_results.py --sql-id sql_44 --stdin
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List


DEBUG_DIR = Path("debug_results")
DATASET_FILE = Path("dataset_exe_result.json")


def load_result_data(args) -> List[Dict[str, Any]]:
    """根据输入来源读取结果数组，支持 JSON/CSV/STDIN"""
    if args.csv_file:
        return load_csv_rows(args.csv_file)
    if args.result_file:
        with open(args.result_file, "r", encoding="utf-8") as f:
            return json.load(f)
    if args.result_json:
        return json.loads(args.result_json)
    if args.stdin:
        print("请粘贴 JSON 数组，输入结束后按 Ctrl-D / Ctrl-Z：")
        text = sys.stdin.read()
        return json.loads(text)
    raise ValueError("必须通过 --csv-file / --result-file / --result-json / --stdin 之一提供结果数据")


def load_csv_rows(csv_path: str) -> List[Dict[str, Any]]:
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = [clean_dict(row) for row in reader]
    if not rows:
        print(f"CSV {csv_path} 为空，返回空数组")
    return rows


def clean_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """去除 Dict 中的 None 键，并尝试把数字字符串转为数值"""
    cleaned = {}
    for k, v in data.items():
        if k is None:
            continue
        cleaned[k] = try_convert_number(v)
    return cleaned


def try_convert_number(value: Any) -> Any:
    if isinstance(value, str):
        stripped = value.strip()
        if stripped == "":
            return ""
        try:
            if "." in stripped:
                return float(stripped)
            return int(stripped)
        except ValueError:
            return value
    return value


def load_debug_record(sql_id: str) -> Dict[str, Any]:
    debug_file = DEBUG_DIR / f"{sql_id}_debug.json"
    if not debug_file.exists():
        raise FileNotFoundError(f"未找到调试文件：{debug_file}")
    with open(debug_file, "r", encoding="utf-8") as f:
        return json.load(f)


def save_debug_record(sql_id: str, record: Dict[str, Any]):
    debug_file = DEBUG_DIR / f"{sql_id}_debug.json"
    with open(debug_file, "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)


def update_debug_result(sql_id: str, record: Dict[str, Any], result_rows: List[Dict[str, Any]]):
    record.setdefault("final_result", {})
    record["final_result"].update({
        "status": "manual_filled",
        "result": result_rows,
        "row_count": len(result_rows),
        "note": "数据由脚本 tools/update_results.py 手动回填"
    })
    return record


def load_dataset_entries() -> List[Dict[str, Any]]:
    if not DATASET_FILE.exists():
        return []
    with open(DATASET_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_dataset_entries(entries: List[Dict[str, Any]]):
    with open(DATASET_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def update_dataset_entry(entries: List[Dict[str, Any]], sql_id: str,
                         sql_text: str, result_rows: List[Dict[str, Any]]):
    """在 dataset_exe_result.json 中同步更新结果"""
    for entry in entries:
        if entry.get("sql_id") == sql_id:
            entry["sql"] = sql_text
            entry["result"] = result_rows
            break
    else:
        entries.append({
            "sql_id": sql_id,
            "sql": sql_text,
            "result": result_rows
        })
    return entries


def main():
    parser = argparse.ArgumentParser(description="回填调试 SQL 的执行结果")
    parser.add_argument("--sql-id", required=True, help="题目 ID，如 sql_44")
    parser.add_argument("--result-file", help="包含执行结果的 JSON 文件路径")
    parser.add_argument("--csv-file", help="包含执行结果的 CSV 文件路径（首行为表头）")
    parser.add_argument("--result-json", help="直接传入 JSON 字符串（数组）")
    parser.add_argument("--stdin", action="store_true", help="从标准输入读取 JSON")
    parser.add_argument("--update-dataset", action="store_true",
                        help="同步更新 dataset_exe_result.json（默认不更新）")
    args = parser.parse_args()

    result_rows = load_result_data(args)
    debug_record = load_debug_record(args.sql_id)
    final_sql = debug_record.get("final_sql") or debug_record.get("attempts", [{}])[-1].get("llm_result", {}).get("pure_sql", "")

    debug_record = update_debug_result(args.sql_id, debug_record, result_rows)
    save_debug_record(args.sql_id, debug_record)
    print(f"已更新 {DEBUG_DIR / f'{args.sql_id}_debug.json'}")

    if args.update_dataset:
        dataset_entries = load_dataset_entries()
        dataset_entries = update_dataset_entry(dataset_entries, args.sql_id, final_sql, result_rows)
        save_dataset_entries(dataset_entries)
        print(f"已同步更新 {DATASET_FILE}")
    else:
        print("未更新 dataset_exe_result.json（如需更新请加 --update-dataset）")


if __name__ == "__main__":
    main()

