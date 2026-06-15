#!/usr/bin/env python3
"""
修复 JSON 文件中的中文 Unicode 转义字符问题
将 \\uXXXX 格式的 Unicode 转义序列转换为实际的中文字符
"""

import json
import os
import sys
from pathlib import Path


def fix_json_file(file_path):
    """
    修复单个 JSON 文件的中文编码问题

    Args:
        file_path: JSON 文件路径

    Returns:
        bool: 是否成功修复
    """
    try:
        # 读取 JSON 文件
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # 重新写入文件，ensure_ascii=False 确保中文字符不被转义
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"✓ 成功修复: {file_path}")
        return True

    except json.JSONDecodeError as e:
        print(f"✗ JSON 解析错误 {file_path}: {e}")
        return False
    except Exception as e:
        print(f"✗ 处理错误 {file_path}: {e}")
        return False


def fix_directory(directory_path):
    """
    修复目录中所有 JSON 文件的中文编码问题

    Args:
        directory_path: 目录路径
    """
    directory = Path(directory_path)

    if not directory.exists():
        print(f"错误: 目录不存在 - {directory_path}")
        return

    if not directory.is_dir():
        print(f"错误: 路径不是目录 - {directory_path}")
        return

    # 查找所有 JSON 文件
    json_files = list(directory.glob("*.json"))

    if not json_files:
        print(f"未找到 JSON 文件在目录: {directory_path}")
        return

    print(f"找到 {len(json_files)} 个 JSON 文件")
    print("-" * 50)

    success_count = 0
    for json_file in json_files:
        if fix_json_file(json_file):
            success_count += 1

    print("-" * 50)
    print(f"修复完成: {success_count}/{len(json_files)} 个文件成功")


def main():
    """主函数"""
    # 默认目录
    default_dir = "core/Memory_Generation/test_node/test_result"

    # 如果提供了命令行参数，使用参数路径
    if len(sys.argv) > 1:
        target_dir = sys.argv[1]
    else:
        target_dir = default_dir

    print(f"开始修复 JSON 文件编码问题")
    print(f"目标目录: {target_dir}")
    print("=" * 50)

    fix_directory(target_dir)


if __name__ == "__main__":
    main()