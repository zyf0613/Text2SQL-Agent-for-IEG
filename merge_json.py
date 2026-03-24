import json
import os
import glob
import re


def merge_json_files(input_folder, output_file):
    """
    合并所有JSON文件中的信息到单个JSON文件，并按SQL ID排序
    """

    # 存储所有合并后的数据
    merged_data = []

    # 查找所有以 sql_ 开头且以 _debug.json 结尾的JSON文件
    pattern = os.path.join(input_folder, "sql_*_debug.json")
    json_files = glob.glob(pattern)

    print(f"找到 {len(json_files)} 个JSON文件")

    # 按sql_id排序文件
    def extract_number(filename_or_id):
        """从文件名或sql_id中提取数字用于排序"""
        match = re.search(r'sql_(\d+)', filename_or_id)
        return int(match.group(1)) if match else float('inf')  # 无数字的排到最后

    json_files.sort(key=lambda x: extract_number(os.path.basename(x)))

    for file_path in json_files:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 提取需要的信息
            sql_id = data.get("sql_id", "")
            final_sql = data.get("final_sql", "")
            result = data.get("final_result", {}).get("result", [])

            # 构建合并后的数据结构
            merged_item = {
                "sql_id": sql_id,
                "sql": final_sql,
                "result": result
            }

            merged_data.append(merged_item)
            print(f"成功处理: {os.path.basename(file_path)}")

        except Exception as e:
            print(f"处理文件 {file_path} 时出错: {str(e)}")

    # 按sql_id的数字顺序排序最终结果
    merged_data.sort(key=lambda x: extract_number(x["sql_id"]))

    # 写入合并后的JSON文件
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(merged_data, f, ensure_ascii=False, indent=2)

        print(f"\n成功合并数据到: {output_file}")
        print(f"总共合并了 {len(merged_data)} 个SQL记录")

    except Exception as e:
        print(f"写入输出文件时出错: {str(e)}")


if __name__ == "__main__":
    import sys
    
    # 支持命令行参数或使用默认值
    if len(sys.argv) >= 2:
        input_folder = sys.argv[1]
    else:
        # 默认使用项目根目录下的debug_results文件夹
        input_folder = os.path.join(os.path.dirname(__file__), "debug_results")
    
    if len(sys.argv) >= 3:
        output_file = sys.argv[2]
    else:
        output_file = "dataset_exe_result.json"

    # 检查输入文件夹是否存在
    if not os.path.exists(input_folder):
        print(f"错误: 文件夹 '{input_folder}' 不存在")
        exit(1)

    # 执行合并
    merge_json_files(input_folder, output_file)