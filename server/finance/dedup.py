# -*- coding: utf-8 -*-
"""Finance — 跨源去重"""

import logging

logger = logging.getLogger(__name__)


def scan_duplicates(db) -> dict:
    """扫描不同账户间同日同金额的疑似重复交易，标记保留一个"""

    # 查找疑似重复
    rows = db.execute("""
        SELECT a.id AS id_a, a.amount, a.trade_date, a.counterparty AS cp_a,
               a.source_type AS src_a, ac_a.name AS acct_a,
               b.id AS id_b, b.counterparty AS cp_b,
               b.source_type AS src_b, ac_b.name AS acct_b
        FROM fin_transactions a
        JOIN fin_transactions b
          ON a.id < b.id
         AND a.trade_date = b.trade_date
         AND a.amount = b.amount
         AND a.source_type != b.source_type
         AND a.is_duplicate = FALSE
         AND b.is_duplicate = FALSE
         AND a.type = 1 AND b.type = 1
        LEFT JOIN fin_accounts ac_a ON a.account_id = ac_a.id
        LEFT JOIN fin_accounts ac_b ON b.account_id = ac_b.id
        ORDER BY a.trade_date DESC
        LIMIT 200
    """).fetchall()

    if not rows:
        return {"found": 0, "marked": 0}

    # 去重策略：保留描述更丰富的一方（通常微信/支付宝比银行有更多商户信息）
    # 银行端标记为 duplicate
    marked = 0
    pairs = []
    for r in rows:
        # 决定保留谁
        a_is_bank = 'bank' in str(r['src_a'])
        b_is_bank = 'bank' in str(r['src_b'])

        if a_is_bank and not b_is_bank:
            keep_id, dup_id = r['id_b'], r['id_a']
        elif b_is_bank and not a_is_bank:
            keep_id, dup_id = r['id_a'], r['id_b']
        else:
            # 两个都是非银行或都是银行，保留描述更长的
            if len(r['cp_b'] or '') > len(r['cp_a'] or ''):
                keep_id, dup_id = r['id_b'], r['id_a']
            else:
                keep_id, dup_id = r['id_a'], r['id_b']

        db.execute(
            "UPDATE fin_transactions SET is_duplicate=TRUE, duplicate_of=%s WHERE id=%s",
            (keep_id, dup_id)
        )
        marked += 1
        pairs.append({
            "kept_id": keep_id,
            "duplicate_id": dup_id,
            "amount_yuan": round(int(r['amount']) / 100, 2),
            "date": str(r['trade_date']),
            "desc_a": str(r['cp_a'] or ''),
            "desc_b": str(r['cp_b'] or ''),
        })

    db.commit()
    return {"found": len(rows), "marked": marked, "pairs": pairs}
