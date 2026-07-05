# -*- coding: utf-8 -*-
"""Finance — 三层分类：关键词 → 缓存 → LLM

缓存机制：同一商户名+同类型（支出/收入），之前被分过类的，
后续自动复用，不需要重复调 LLM。系统越用越聪明。
"""

import logging
import re
import json
from db import get_db

logger = logging.getLogger(__name__)


def _build_keyword_rules(categories: list) -> list[tuple]:
    """将分类表的关键词字段拆解为 (cat_id, cat_name, kw_len, kw) 规则列表"""
    rules = []
    for c in categories:
        kws = (c.get('keywords', '') or '').split(',')
        for kw in kws:
            kw = kw.strip()
            if kw and len(kw) >= 2:
                rules.append((c['id'], c['name'], len(kw), kw.lower()))
    rules.sort(key=lambda x: -x[2])
    return rules


def _load_cache(db) -> dict:
    """从已分类的交易中加载 商户名→分类ID 的缓存

    缓存 key: (counterparty, type) → category_id
    同一商户不同方向（支出 vs 收入）可能分到不同分类
    """
    rows = db.execute(
        """SELECT DISTINCT ON (counterparty, type)
               counterparty, type, category_id
           FROM fin_transactions
           WHERE category_id IS NOT NULL
             AND counterparty != ''
             AND categorized_by IN ('keyword', 'llm', 'cache')
           ORDER BY counterparty, type, updated_at DESC"""
    ).fetchall()

    cache = {}
    for r in rows:
        key = (r['counterparty'].strip(), r['type'])
        cache[key] = r['category_id']
    return cache


def categorize_rows(rows: list[dict], categories: list, db=None) -> dict:
    """对预览行做三层分类（不写DB，不传金额给AI）

    rows: 每个 dict 有 counterparty, description, type, _category_id
    返回: {categorized: int, by_keyword: int, by_cache: int, by_llm: int}
    """
    if db is None:
        db = get_db()

    rules = _build_keyword_rules(categories)
    cache = _load_cache(db)

    keyword_count = 0
    cache_count = 0
    llm_batch = []

    for row in rows:
        if row.get('_category_id'):
            continue

        search = f"{row.get('counterparty', '')} {row.get('description', '')}".lower()
        row_type = row.get('type', 1)

        # ── 第一层：关键词 ──
        matched = None
        for cat_id, cat_name, _, kw in rules:
            if kw in search:
                matched = (cat_id, cat_name)
                break

        if matched:
            row['_category_id'] = matched[0]
            row['_category_name'] = matched[1]
            keyword_count += 1
            continue

        # ── 第二层：缓存（同商户+同类型之前分过类） ──
        cp = row.get('counterparty', '').strip()
        cache_key = (cp, row_type)
        if cp and cache_key in cache:
            cached_cat_id = cache[cache_key]
            cat_name = next((c['name'] for c in categories if c['id'] == cached_cat_id), '')
            row['_category_id'] = cached_cat_id
            row['_category_name'] = cat_name
            cache_count += 1
            continue

        # ── 第三层：LLM ──
        llm_batch.append(row)

    if llm_batch:
        _call_llm_batch(llm_batch, categories)

    llm_count = sum(1 for r in llm_batch if r.get('_category_id'))
    return {
        "categorized": keyword_count + cache_count + llm_count,
        "by_keyword": keyword_count,
        "by_cache": cache_count,
        "by_llm": llm_count,
    }


def batch_categorize() -> dict:
    """对所有已入库但未分类的交易执行三层归类"""
    db = get_db()
    rows = db.execute(
        "SELECT id, counterparty, description, type FROM fin_transactions "
        "WHERE category_id IS NULL AND is_duplicate=FALSE"
    ).fetchall()

    if not rows:
        return {"total": 0, "categorized": 0, "by_keyword": 0, "by_cache": 0, "by_llm": 0}

    cats = db.execute(
        "SELECT id, name, keywords FROM fin_categories WHERE keywords != '' ORDER BY sort_order"
    ).fetchall()

    rules = _build_keyword_rules(cats)
    cache = _load_cache(db)

    keyword_count = 0
    cache_count = 0
    llm_batch = []

    for tx in rows:
        search = f"{tx['counterparty']} {tx['description']}".lower()
        tx_type = tx['type']

        # 关键词
        matched = None
        for cat_id, cat_name, _, kw in rules:
            if kw in search:
                matched = cat_id
                break

        if matched:
            db.execute(
                "UPDATE fin_transactions SET category_id=%s, categorized_by='keyword', updated_at=NOW() WHERE id=%s",
                (matched, tx['id'])
            )
            keyword_count += 1
            continue

        # 缓存
        cp = (tx['counterparty'] or '').strip()
        cache_key = (cp, tx_type)
        if cp and cache_key in cache:
            db.execute(
                "UPDATE fin_transactions SET category_id=%s, categorized_by='cache', updated_at=NOW() WHERE id=%s",
                (cache[cache_key], tx['id'])
            )
            cache_count += 1
            continue

        # LLM
        llm_batch.append({
            'id': tx['id'],
            'counterparty': tx['counterparty'] or '',
            'description': tx['description'] or '',
            'type': tx_type,
        })

    if llm_batch:
        _call_llm_batch_db(llm_batch, cats, db)

    llm_count = sum(1 for tx in llm_batch if
        db.execute("SELECT category_id FROM fin_transactions WHERE id=%s", (tx['id'],)).fetchone()['category_id'] is not None
    )

    db.commit()
    return {
        "total": len(rows),
        "categorized": keyword_count + cache_count + llm_count,
        "by_keyword": keyword_count,
        "by_cache": cache_count,
        "by_llm": llm_count,
    }


def _call_llm_batch(rows: list[dict], categories: list):
    """批量 LLM 分类"""
    from config import LLM_API_KEY, LLM_MODEL
    if not LLM_API_KEY or not rows:
        return

    cat_map = {c['id']: c['name'] for c in categories}

    for batch_start in range(0, len(rows), 15):
        batch = rows[batch_start:batch_start + 15]
        try:
            import requests
            cat_list = "\n".join(f"{c['id']}={c['name']}" for c in categories)

            items_lines = []
            for i, row in enumerate(batch):
                text = f"{row.get('counterparty', '')} {row.get('description', '')}".strip()[:80]
                if not text:
                    text = "未知交易"
                items_lines.append(f"{i}: {text}")

            prompt = f"""为每条交易选择最合适的类别ID。

交易:
{chr(10).join(items_lines)}

类别ID:
{cat_list}

只输出JSON数组，每个元素是 [序号, 类别ID]。
无法确定填 0。示例: [[0,3],[1,7],[2,0]]
仅输出JSON数组，不要其他内容。"""

            resp = requests.post(
                "https://api.deepseek.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {LLM_API_KEY}"},
                json={
                    "model": LLM_MODEL,
                    "messages": [
                        {"role": "system", "content": "你是财务分类助手。只输出JSON数组。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.1, "max_tokens": 600,
                },
                timeout=60,
            )

            content = resp.json()["choices"][0]["message"]["content"]
            logger.info("LLM batch %d-%d response: %s", batch_start, batch_start+len(batch), content[:200])

            # 解析 [[0,3],[1,7],[2,0]] 格式
            arr_match = re.search(r'\[(\[.*?\])*\]', content.replace('\n', ''))
            if arr_match:
                try:
                    arr = json.loads(arr_match.group())
                    for item in arr:
                        if isinstance(item, list) and len(item) == 2:
                            idx, cat_id = item[0], item[1]
                            if isinstance(idx, int) and isinstance(cat_id, int):
                                if 0 <= idx < len(batch) and cat_id > 0 and cat_id in cat_map:
                                    batch[idx]['_category_id'] = cat_id
                                    batch[idx]['_category_name'] = cat_map[cat_id]
                except json.JSONDecodeError:
                    pass
        except Exception as e:
            logger.warning("LLM batch %d failed: %s", batch_start, e)


def _call_llm_batch_db(rows: list[dict], categories: list, db):
    """批量 LLM 分类（写 DB）"""
    from config import LLM_API_KEY, LLM_MODEL
    if not LLM_API_KEY or not rows:
        return

    cat_map = {c['id']: c['name'] for c in categories}

    for batch_start in range(0, len(rows), 15):
        batch = rows[batch_start:batch_start + 15]
        try:
            import requests
            cat_list = "\n".join(f"{c['id']}={c['name']}" for c in categories)

            items_lines = []
            for i, row in enumerate(batch):
                text = f"{row.get('counterparty', '')} {row.get('description', '')}".strip()[:80]
                if not text: text = "未知交易"
                items_lines.append(f"{i}: {text}")

            prompt = f"""为每条交易选择最合适的类别ID。

交易:
{chr(10).join(items_lines)}

类别ID:
{cat_list}

只输出JSON数组，每个元素是 [序号, 类别ID]。
无法确定填 0。示例: [[0,3],[1,7],[2,0]]
仅输出JSON数组，不要其他内容。"""

            resp = requests.post(
                "https://api.deepseek.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {LLM_API_KEY}"},
                json={
                    "model": LLM_MODEL,
                    "messages": [
                        {"role": "system", "content": "你是财务分类助手。只输出JSON数组。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.1, "max_tokens": 600,
                },
                timeout=60,
            )

            content = resp.json()["choices"][0]["message"]["content"]
            arr_match = re.search(r'\[(\[.*?\])*\]', content.replace('\n', ''))
            if arr_match:
                try:
                    arr = json.loads(arr_match.group())
                    for item in arr:
                        if isinstance(item, list) and len(item) == 2:
                            idx, cat_id = item[0], item[1]
                            if isinstance(idx, int) and isinstance(cat_id, int):
                                if 0 <= idx < len(batch) and cat_id > 0 and cat_id in cat_map:
                                    db.execute(
                                        "UPDATE fin_transactions SET category_id=%s, categorized_by='llm', updated_at=NOW() WHERE id=%s",
                                        (cat_id, batch[idx]['id'])
                                    )
                except json.JSONDecodeError:
                    pass
        except Exception as e:
            logger.warning("LLM batch %d failed: %s", batch_start, e)


def _call_llm(text: str, categories: list) -> int | None:
    """单条 LLM 分类（保留兼容）"""
    from config import LLM_API_KEY, LLM_MODEL
    if not LLM_API_KEY:
        return None
    try:
        import requests
        cat_list = "\n".join(f"- ID={c['id']}: {c['name']}" for c in categories)
        resp = requests.post(
            "https://api.deepseek.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {LLM_API_KEY}"},
            json={
                "model": LLM_MODEL,
                "messages": [
                    {"role": "system", "content": "你是财务分类助手。只返回JSON：{\"category_id\": <数字>}。不确定返回null。"},
                    {"role": "user", "content": f"交易描述: \"{text}\"\n类别:\n{cat_list}"},
                ],
                "temperature": 0.1, "max_tokens": 50,
            },
            timeout=15,
        )
        content = resp.json()["choices"][0]["message"]["content"]
        match = re.search(r'"category_id":\s*(\d+)', content)
        if match:
            cat_id = int(match.group(1))
            if any(c['id'] == cat_id for c in categories):
                return cat_id
    except Exception as e:
        logger.warning("LLM 分类失败: %s", e)
    return None
