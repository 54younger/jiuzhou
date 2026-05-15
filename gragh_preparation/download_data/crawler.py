"""
九州奇幻世界百科 - 灰机Wiki 爬虫
目标：https://jiuzhou.huijiwiki.com
使用 MediaWiki API 批量获取所有页面数据

使用方法：
  pip install curl_cffi          ← 关键依赖，用于绕过 Cloudflare TLS 检测
  python crawler.py

输出文件：
    data/pages_list.json     - 所有页面 ID + 标题（默认包含正文页和分类页）
  data/pages_content.json  - 每页完整 wikitext 内容
  data/pages_parsed.json   - 每页解析后的摘要/分类/链接
  data/categories.json     - 全站分类体系
  data/summary.json        - 爬取统计摘要
"""

# curl_cffi 模拟真实浏览器 TLS 指纹，绕过 Cloudflare Bot Management (__cf_bm)
# 普通 requests 库的 TLS 握手特征会被 Cloudflare 识别并返回 403
try:
    from curl_cffi import requests as cf_requests
    print("✅ curl_cffi 已加载，将模拟 Chrome TLS 指纹")
except ImportError:
    print("❌ 未找到 curl_cffi！请先运行：pip install curl_cffi")
    raise SystemExit(1)

import json
import time
import os
from datetime import datetime

# ── 配置 ──────────────────────────────────────────────────
BASE_URL   = "https://jiuzhou.huijiwiki.com/api.php"
OUTPUT_DIR = "data"
DELAY      = 0.5      # 每次请求间隔（秒），避免给服务器过多压力
BATCH_SIZE = 50       # 每批获取页面数（MediaWiki API 上限 50）
MAX_PAGES  = None     # None=爬全站；改成整数如 100 只爬前100页（测试用）
NAMESPACES_TO_CRAWL = (0, 14)  # 0=正文页，14=分类页
# 分类树配置：默认抓取根分类为 '事件' 和所有名称中包含 '人物' 的分类
# 若设为 None 则自动从全站分类中筛选；也可以指定显式列表，例如 ['事件','人物']
CATEGORY_ROOT_FILTERS = None
# 递归深度限制，防止无限循环（None=无限制）
CATEGORY_MAX_DEPTH = 6

# impersonate 让 curl_cffi 完整模拟该浏览器的 TLS ClientHello 指纹
# 无需手动设置 User-Agent / Cookie，Cloudflare 看到的就是真实浏览器
SESSION = cf_requests.Session(impersonate="chrome124")

os.makedirs(OUTPUT_DIR, exist_ok=True)


# ── 工具函数 ─────────────────────────────────────────────
def api_get(params: dict, retries: int = 3) -> dict:
    """带重试的 API GET 请求"""
    params["format"] = "json"
    for attempt in range(retries):
        try:
            resp = SESSION.get(BASE_URL, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"  ⚠ 请求失败 (attempt {attempt+1}/{retries}): {e}")
            time.sleep(2 ** attempt)
    return {}


def save_json(data, filename: str):
    path = os.path.join(OUTPUT_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    size = len(data) if isinstance(data, (list, dict)) else "?"
    print(f"  ✅ 已保存 → {path}  ({size} 条)")


# ── Step 1: 获取所有页面列表 ──────────────────────────────
def fetch_all_pages(namespaces: tuple[int, ...] = NAMESPACES_TO_CRAWL) -> list:
    """遍历 allpages API，返回 [{pageid, ns, title}, ...]"""
    print(f"\n📋 Step 1: 获取页面列表 (namespaces={namespaces}) ...")
    pages_by_id = {}

    for namespace in namespaces:
        print(f"  → namespace={namespace} ...")
        apcontinue = None

        while True:
            params = {
                "action": "query",
                "list": "allpages",
                "apnamespace": namespace,
                "aplimit": BATCH_SIZE,
            }
            if apcontinue:
                params["apcontinue"] = apcontinue

            data = api_get(params)
            batch = data.get("query", {}).get("allpages", [])
            for page in batch:
                pages_by_id[page["pageid"]] = page

            print(f"    已获取 {len(pages_by_id)} 页 ...", end="\r")

            apcontinue = data.get("continue", {}).get("apcontinue")
            if not apcontinue:
                break

            if MAX_PAGES and len(pages_by_id) >= MAX_PAGES:
                break

            time.sleep(DELAY)

        if MAX_PAGES and len(pages_by_id) >= MAX_PAGES:
            break

    pages = sorted(pages_by_id.values(), key=lambda page: (page.get("ns", 0), page["pageid"]))
    if MAX_PAGES:
        pages = pages[:MAX_PAGES]

    print(f"\n  共找到 {len(pages)} 个页面")
    return pages


# ── Step 2: 批量获取页面 wikitext 原文 ───────────────────
def fetch_pages_wikitext(page_ids: list) -> dict:
    """按 pageids 批量拉取 wikitext 原始内容"""
    print(f"\n📄 Step 2: 获取页面 wikitext 内容 (共 {len(page_ids)} 页) ...")
    results = {}

    for i in range(0, len(page_ids), BATCH_SIZE):
        batch = page_ids[i: i + BATCH_SIZE]
        params = {
            "action": "query",
            "pageids": "|".join(str(pid) for pid in batch),
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
        }
        data = api_get(params)
        for pid_str, page in data.get("query", {}).get("pages", {}).items():
            pid = int(pid_str)
            revisions = page.get("revisions", [])
            content = ""
            if revisions:
                content = revisions[0].get("slots", {}).get("main", {}).get("*", "")
            results[pid] = {"title": page.get("title", ""), "wikitext": content}

        done = min(i + BATCH_SIZE, len(page_ids))
        print(f"  进度: {done}/{len(page_ids)} ({100*done//len(page_ids)}%)", end="\r")
        time.sleep(DELAY)

    print(f"\n  完成，共获取 {len(results)} 页内容")
    return results


# ── Step 3: 批量获取页面摘要 + 分类 + 内链 ───────────────
def fetch_pages_meta(page_ids: list) -> dict:
    """批量拉取：纯文本摘要、所属分类、内部链接"""
    print(f"\n🔍 Step 3: 获取页面元数据（摘要/分类/链接）...")
    results = {}

    for i in range(0, len(page_ids), 20):   # extracts 每批建议 ≤20
        batch = page_ids[i: i + 20]
        params = {
            "action": "query",
            "pageids": "|".join(str(pid) for pid in batch),
            "prop": "extracts|categories|links",
            "exintro": True,
            "explaintext": True,
            "exsectionformat": "plain",
            "cllimit": 50,
            "pllimit": 100,
            "plnamespace": "0|14",
        }
        data = api_get(params)
        for pid_str, page in data.get("query", {}).get("pages", {}).items():
            pid = int(pid_str)
            cats  = [c["title"].replace("Category:", "").replace("分类:", "")
                     for c in page.get("categories", [])]
            links = [lk["title"] for lk in page.get("links", [])]
            results[pid] = {
                "title":      page.get("title", ""),
                "extract":    page.get("extract", ""),
                "categories": cats,
                "links":      links,
            }

        done = min(i + 20, len(page_ids))
        print(f"  进度: {done}/{len(page_ids)} ({100*done//len(page_ids)}%)", end="\r")
        time.sleep(DELAY)

    print(f"\n  完成，共获取 {len(results)} 页元数据")
    return results


# ── Step 4: 获取分类体系 ──────────────────────────────────
def fetch_categories() -> list:
    """获取全站分类列表"""
    print(f"\n🗂  Step 4: 获取分类体系 ...")
    cats = []
    accontinue = None

    while True:
        params = {
            "action": "query",
            "list": "allcategories",
            "aclimit": BATCH_SIZE,
            "aclprop": "size",
        }
        if accontinue:
            params["accontinue"] = accontinue

        data = api_get(params)
        cats.extend(data.get("query", {}).get("allcategories", []))
        accontinue = data.get("continue", {}).get("accontinue")
        if not accontinue:
            break
        time.sleep(DELAY)

    print(f"  共找到 {len(cats)} 个分类")
    return cats


def fetch_category_members(categories: list) -> dict:
    """为每个分类拉取其成员：子分类（ns=14）和页面（ns=0）。
    返回 { category_name: { 'pages': [...], 'subcats': [...] } }
    """
    print(f"\n🧾 获取每个分类的成员（pages + subcategories）...")
    results = {}

    for idx, c in enumerate(categories, 1):
        # categories 列表中元素通常是 {'*': '分类名'}
        cat_name = c.get("*") if isinstance(c, dict) else str(c)
        if not cat_name:
            continue

        members_pages = []
        members_subcats = []
        cmcontinue = None

        while True:
            params = {
                "action": "query",
                "list": "categorymembers",
                "cmtitle": f"Category:{cat_name}",
                "cmlimit": 500,
                "cmtype": "page|subcat",
            }
            if cmcontinue:
                params["cmcontinue"] = cmcontinue

            data = api_get(params)
            batch = data.get("query", {}).get("categorymembers", [])
            for m in batch:
                ns = m.get("ns")
                title = m.get("title", "")
                if ns == 14:
                    # 子分类标题通常形如 'Category:子分类名'
                    sub = title.replace("Category:", "").replace("分类:", "")
                    members_subcats.append(sub)
                else:
                    members_pages.append(title)

            cmcontinue = data.get("continue", {}).get("cmcontinue")
            if not cmcontinue:
                break
            time.sleep(DELAY)

        results[cat_name] = {
            "pages": members_pages,
            "subcats": members_subcats,
            "total": len(members_pages) + len(members_subcats),
        }

        if idx % 20 == 0:
            print(f"  已处理 {idx}/{len(categories)} 个分类...", end="\r")
        time.sleep(0.05)

    print(f"\n  完成，共处理 {len(results)} 个分类")
    return results


def fetch_categorymembers_simple(cat_name: str) -> dict:
    """拉取单个分类的成员（一次性，不做递归）。返回 {'pages':[], 'subcats':[]}"""
    members_pages = []
    members_subcats = []
    cmcontinue = None
    while True:
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": f"Category:{cat_name}",
            "cmlimit": 500,
            "cmtype": "page|subcat",
        }
        if cmcontinue:
            params["cmcontinue"] = cmcontinue

        data = api_get(params)
        batch = data.get("query", {}).get("categorymembers", [])
        for m in batch:
            ns = m.get("ns")
            title = m.get("title", "")
            if ns == 14:
                sub = title.replace("Category:", "").replace("分类:", "")
                members_subcats.append(sub)
            else:
                members_pages.append(title)

        cmcontinue = data.get("continue", {}).get("cmcontinue")
        if not cmcontinue:
            break
        time.sleep(DELAY)

    return {"pages": members_pages, "subcats": members_subcats}


def build_category_tree(roots: list[str], max_depth: int | None = CATEGORY_MAX_DEPTH) -> dict:
    """从根分类列表递归构建树形结构，返回 { root: {...} }。
    使用 visited 集合避免循环，并遵守 max_depth。
    节点格式： { 'name': str, 'pages': [...], 'subcats': [ child_nodes ] }
    """
    tree = {}
    visited = set()

    def dfs(cat_name: str, depth: int):
        key = cat_name
        if key in visited:
            return {"name": cat_name, "pages": [], "subcats": [], "note": "(cycle)"}
        if max_depth is not None and depth > max_depth:
            return {"name": cat_name, "pages": [], "subcats": [], "note": "(max_depth)"}
        visited.add(key)
        members = fetch_categorymembers_simple(cat_name)
        node = {"name": cat_name, "pages": members.get("pages", []), "subcats": []}
        for sub in members.get("subcats", []):
            child = dfs(sub, depth + 1)
            node["subcats"].append(child)
        return node

    for r in roots:
        tree[r] = dfs(r, 1)

    return tree


# ── 主流程 ────────────────────────────────────────────────
def main():
    start_time = datetime.now()
    print("=" * 60)
    print("  九州奇幻世界百科 爬虫启动")
    print(f"  时间: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  目标: {BASE_URL}")
    print("=" * 60)

    pages      = fetch_all_pages()
    save_json(pages, "pages_list.json")

    page_ids   = [p["pageid"] for p in pages]

    wikitext   = fetch_pages_wikitext(page_ids)
    save_json(wikitext, "pages_content.json")

    meta       = fetch_pages_meta(page_ids)
    save_json(meta, "pages_parsed.json")

    categories = fetch_categories()
    save_json(categories, "categories.json")

    # ── 额外：根据配置构建分类树（默认根为 '事件' 与所有含 '人物' 的分类）
    # 如果需要仅抓取少数分类，可设置 CATEGORY_ROOT_FILTERS
    if CATEGORY_ROOT_FILTERS is None:
        roots = [c.get("*") for c in categories if isinstance(c, dict) and "人物" in c.get("*", "")]
        if "事件" not in roots:
            roots.insert(0, "事件")
    else:
        roots = CATEGORY_ROOT_FILTERS

    print(f"\n📂 将为 {len(roots)} 个根分类构建树：{roots[:5]}{'...' if len(roots)>5 else ''}")
    category_tree = build_category_tree(roots, max_depth=CATEGORY_MAX_DEPTH)
    save_json(category_tree, "category_tree.json")

    elapsed = (datetime.now() - start_time).total_seconds()
    summary = {
        "crawled_at":         start_time.isoformat(),
        "elapsed_seconds":    round(elapsed, 1),
        "total_pages":        len(pages),
        "pages_with_content": sum(1 for v in wikitext.values() if v["wikitext"]),
        "total_categories":   len(categories),
        "total_links":        sum(len(v["links"]) for v in meta.values()),
        "namespaces_crawled": list(NAMESPACES_TO_CRAWL),
        "base_url":           BASE_URL,
    }
    save_json(summary, "summary.json")

    print("\n" + "=" * 60)
    print(f"  🎉 爬取完成！耗时 {elapsed:.0f} 秒")
    print(f"  📊 页面总数:  {summary['total_pages']}")
    print(f"  📊 有内容页:  {summary['pages_with_content']}")
    print(f"  📊 分类总数:  {summary['total_categories']}")
    print(f"  📊 内部链接:  {summary['total_links']}")
    print("=" * 60)


if __name__ == "__main__":
    main()
