#!/usr/bin/env python3
"""检查事件的时序信息和来源覆盖情况"""
import json
import re
from pathlib import Path
from collections import Counter

OUTPUT_DIR = Path('duild_graph/output/full')
nodes_path = OUTPUT_DIR / 'nodes.json'
edges_path = OUTPUT_DIR / 'edges.json'

if not nodes_path.exists() or not edges_path.exists():
    print(f"❌ 找不到输出文件:{OUTPUT_DIR}")
    exit(1)

# 加载数据
nodes = json.loads(nodes_path.read_text(encoding='utf-8'))
edges = json.loads(edges_path.read_text(encoding='utf-8'))

# 过滤事件
events = {n['id']: n for n in nodes if n['entity_type'] == 'Event'}
print(f"总事件数:{len(events)}")
print()

# ═══════════════════════════════════════════════════════════
# 第一部分:时序信息覆盖统计
# ═══════════════════════════════════════════════════════════

# 检查时间属性（现在包括规则提取的 event_time, event_date）
time_keys = {'时间', '发生时间', '年份', '朝代', '时代', '日期', '历年', 'event_time', 'event_date'}
events_with_time_attr = set()
time_attr_dist = Counter()

for event_id, event in events.items():
    props = event.get('properties', {})
    for key in props.keys():
        if any(tk in key for tk in time_keys) or key in time_keys:
            events_with_time_attr.add(event_id)
            time_attr_dist[key] += 1

print(f"✅ 有时间属性的事件:{len(events_with_time_attr)} / {len(events)} ({100*len(events_with_time_attr)/len(events):.1f}%)")
if time_attr_dist:
    print("   时间属性类型:")
    for attr, cnt in time_attr_dist.most_common(10):
        print(f"     {attr:20s}: {cnt}")
print()

# 检查时序关系（BEFORE / BELONGS_TO）
events_with_before = set()
events_with_belongs_to = set()
before_count = 0
belongs_to_count = 0

for edge in edges:
    rel = edge['relation']
    src = edge['source']
    tgt = edge['target']

    if rel == 'BEFORE':
        before_count += 1
        if src in events:
            events_with_before.add(src)
        if tgt in events:
            events_with_before.add(tgt)
    elif rel == 'BELONGS_TO':
        belongs_to_count += 1
        if src in events:
            events_with_belongs_to.add(src)
        if tgt in events:
            events_with_belongs_to.add(tgt)

events_with_timeline_rel = events_with_before | events_with_belongs_to
print(f"✅ 有时序关系的事件:{len(events_with_timeline_rel)} / {len(events)} ({100*len(events_with_timeline_rel)/len(events):.1f}%)")
print(f"   - BEFORE (早于/晚于):{before_count} 条边，涉及 {len(events_with_before)} 事件")
print(f"   - BELONGS_TO (属于):{belongs_to_count} 条边，涉及 {len(events_with_belongs_to)} 事件")
print()

# 交集和并集统计
events_with_both = events_with_time_attr & events_with_timeline_rel
events_with_attr_only = events_with_time_attr - events_with_timeline_rel
events_with_rel_only = events_with_timeline_rel - events_with_time_attr
events_with_neither = set(events.keys()) - events_with_time_attr - events_with_timeline_rel

print(f"📊 覆盖统计:")
print(f"   既有属性又有关系:{len(events_with_both)} ({100*len(events_with_both)/len(events):.1f}%)")
print(f"   仅有时间属性:{len(events_with_attr_only)} ({100*len(events_with_attr_only)/len(events):.1f}%)")
print(f"   仅有时序关系:{len(events_with_rel_only)} ({100*len(events_with_rel_only)/len(events):.1f}%)")
print(f"   都没有:{len(events_with_neither)} ({100*len(events_with_neither)/len(events):.1f}%)")
print(f"   有任意时序信息（属性或关系）:{len(events_with_time_attr | events_with_timeline_rel)} / {len(events)} ({100*len(events_with_time_attr | events_with_timeline_rel)/len(events):.1f}%)")
print()

# ═══════════════════════════════════════════════════════════
# 第二部分:缥缈录来源的引用匹配
# ═══════════════════════════════════════════════════════════

print("\n" + "="*80)
print("缥缈录相关事件分析")
print("="*80)

# 找出来源中包含"缥缈录"的事件
events_from_piaomiao = {}
for event_id, event in events.items():
    props = event.get('properties', {})
    sources = props.get('来源', []) if isinstance(props.get('来源'), list) else [props.get('来源', '')]

    for source in sources:
        if isinstance(source, str) and '缥缈录' in source:
            events_from_piaomiao[event_id] = event
            break

print(f"\n✅ 来源包含\"缥缈录\"的事件:{len(events_from_piaomiao)} 个")

if events_from_piaomiao:
    print("\n分析这些事件的 references:")

    # 正则提取 "原文:" 或 "原文:" 后的内容（支持半角和全角冒号）
    original_text_pattern = re.compile(r'原文[\::]\s*(.+?)(?:$|<|《)', re.DOTALL)

    matched_refs = []
    unmatched_refs = []

    for event_id, event in events_from_piaomiao.items():
        props = event.get('properties', {})
        references = props.get('references', [])

        if not references:
            continue

        for ref in references if isinstance(references, list) else [references]:
            if not isinstance(ref, str):
                continue

            m = original_text_pattern.search(ref)
            if m:
                original_text = m.group(1).strip()[:100]  # 取前100字
                # 移除末尾的常见标点和括号
                original_text = original_text.rstrip('。，；！？）)>》')
                if original_text:  # 只有在清理后仍有内容时才保存
                    matched_refs.append({
                        'event': event_id,
                        'ref': ref[:150],
                        'original_text': original_text
                    })
            else:
                unmatched_refs.append({
                    'event': event_id,
                    'ref': ref
                })

    print(f"\n   - 能提取 '原文:' 的引用: {len(matched_refs)} 条")
    if matched_refs:
        print("\n   示例(前5条):")
        for item in matched_refs[:5]:
            print(f"     事件:{item['event']}")
            print(f"     ref:{item['ref'][:100]}...")
            print(f"     原文:{item['original_text']}")
            print()

    print(f"\n   - 无法提取 '原文:' 的引用: {len(unmatched_refs)} 条")
    if unmatched_refs:
        print("\n   示例（前5条）:")
        for item in unmatched_refs[:5]:
            print(f"     事件:{item['event']}")
            print(f"     ref:{item['ref'][:100]}...")
            print()

    # 汇总
    print(f"\n📊 缥缈录事件统计:")
    print(f"   - 有references的事件:{len([e for e in events_from_piaomiao.values() if e.get('properties', {}).get('references')])}")
    print(f"   - 引用总数:{len(matched_refs) + len(unmatched_refs)}")
    print(f"   - 可匹配率:{100*len(matched_refs)/(len(matched_refs)+len(unmatched_refs)) if (len(matched_refs)+len(unmatched_refs))>0 else 0:.1f}%")

    # ═══════════════════════════════════════════════════════════
    # 第四部分: 原文匹配到books中的内容
    # ═══════════════════════════════════════════════════════════

    if matched_refs:
        print(f"\n" + "="*80)
        print(f"尝试匹配原文到books/目录中的内容")
        print("="*80)

        # 加载缥缈录的所有内容
        books_dir = Path('books')
        if not books_dir.exists():
            print(f"❌ 找不到 books 目录")
        else:
            books = {}
            book_files = sorted(books_dir.glob('九州_缥缈录*.txt'))
            print(f"\n📚 加载 {len(book_files)} 本书籍...")
            for book_path in book_files:
                try:
                    books[book_path.stem] = book_path.read_text(encoding='utf-8')
                    print(f"   ✓ {book_path.name} ({len(books[book_path.stem])} 字)")
                except Exception as e:
                    print(f"   ✗ {book_path.name}: {e}")

            # 尝试匹配提取的原文
            matched_to_books = 0
            unmatched_to_books = 0
            matched_items = []

            print(f"\n🔍 检查 {len(matched_refs)} 条原文引用...")
            for item in matched_refs:
                original_text = item['original_text']
                found = False

                # 逐本书查找
                for book_name, book_content in books.items():
                    if original_text in book_content:
                        matched_to_books += 1
                        matched_items.append({
                            'event': item['event'],
                            'original_text': original_text,
                            'book': book_name
                        })
                        found = True
                        break

                if not found:
                    unmatched_to_books += 1

            print(f"\n📊 原文匹配统计:")
            print(f"   - 匹配到books: {matched_to_books} / {len(matched_refs)} ({100*matched_to_books/len(matched_refs) if len(matched_refs)>0 else 0:.1f}%)")
            print(f"   - 无法匹配: {unmatched_to_books} / {len(matched_refs)} ({100*unmatched_to_books/len(matched_refs) if len(matched_refs)>0 else 0:.1f}%)")

            if matched_items:
                print(f"\n   匹配示例(前5条):")
                for item in matched_items[:5]:
                    print(f"     事件: {item['event']}")
                    print(f"     来源: {item['book']}")
                    print(f"     原文: {item['original_text']}")
                    print()

# ═══════════════════════════════════════════════════════════
# 第三部分:缺失时序信息的事件示例
# ═══════════════════════════════════════════════════════════

if events_with_neither:
    print(f"\n" + "="*80)
    print(f"⚠️  完全没有时序信息的事件（{len(events_with_neither)} 个）")
    print("="*80)
    print("   示例（前10个）:")
    for event_id in sorted(events_with_neither)[:10]:
        event = events[event_id]
        sources = event.get('properties', {}).get('来源', '无')
        print(f"     - {event_id:30s}  来源:{sources}")
