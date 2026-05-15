#!/usr/bin/env python3
"""清洁数据：替换全角符号为半角符号"""
import json
from pathlib import Path

# 全角到半角的映射表
FULLWIDTH_TO_HALFWIDTH = {
    '：': ':',
    '，': ',',
    '。': '.',
    '；': ';',
    '！': '!',
    '？': '?',
    '（': '(',
    '）': ')',
    '「': '"',
    '」': '"',
    '【': '[',
    '】': ']',
    '《': '<',
    '》': '>',
    '—': '-',
    '·': '·',
}

def clean_text(text: str) -> str:
    """替换文本中的全角符号为半角符号"""
    for fullwidth, halfwidth in FULLWIDTH_TO_HALFWIDTH.items():
        text = text.replace(fullwidth, halfwidth)
    return text

def clean_data_recursive(obj):
    """递归清洁数据结构中的所有字符串"""
    if isinstance(obj, dict):
        return {key: clean_data_recursive(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [clean_data_recursive(item) for item in obj]
    elif isinstance(obj, str):
        return clean_text(obj)
    else:
        return obj

def main():
    # 清洁 JSON 数据
    print("=" * 70)
    print("清洁 data/pages_content_filtered.json")
    print("=" * 70)

    input_path = Path('data/pages_content_filtered.json')
    output_path = Path('data/pages_content_filtered_cleaned.json')

    if not input_path.exists():
        print(f"❌ 找不到输入文件: {input_path}")
    else:
        print(f"📖 读取文件: {input_path}")
        data = json.loads(input_path.read_text(encoding='utf-8'))
        print(f"   共 {len(data)} 个页面")

        print(f"\n🔄 清洁数据中...")
        cleaned_data = clean_data_recursive(data)

        print(f"✅ 保存到: {output_path}")
        output_path.write_text(json.dumps(cleaned_data, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f"   完成！\n")

    # 清洁 books 目录下的所有文本文件
    print("=" * 70)
    print("清洁 books/ 目录下的所有文本文件")
    print("=" * 70)

    books_dir = Path('books')
    if not books_dir.exists():
        print(f"❌ 找不到 books 目录")
        return

    txt_files = sorted(books_dir.glob('*.txt'))
    print(f"📚 找到 {len(txt_files)} 个文本文件\n")

    for txt_file in txt_files:
        print(f"处理: {txt_file.name}")

        # 读取原始文件
        content = txt_file.read_text(encoding='utf-8')
        original_size = len(content)

        # 清洁内容
        cleaned_content = clean_text(content)
        cleaned_size = len(cleaned_content)

        # 覆写原文件
        txt_file.write_text(cleaned_content, encoding='utf-8')

        size_kb_orig = original_size / 1024
        size_kb_clean = cleaned_size / 1024
        print(f"  ✓ {size_kb_orig:.1f}KB → {size_kb_clean:.1f}KB")

    print(f"\n✅ 所有文件清洁完成！")

if __name__ == '__main__':
    main()
