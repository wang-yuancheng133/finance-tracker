# -*- coding: utf-8 -*-
"""Finance API — 分类 / 账户 / 交易 CRUD + 预算"""

import logging
import uuid
import hashlib
from datetime import datetime
from flask import Blueprint, request
from db import get_db
from helpers import ok, err, server_error

logger = logging.getLogger(__name__)

finance_bp = Blueprint('finance', __name__)


def _learn_counterparty(db, category_id: int, counterparty: str):
    """规则引擎：把商户名追加到目标分类的 keywords 中（去重）"""
    if not category_id or not counterparty:
        return
    cp = counterparty.strip()
    if not cp or len(cp) < 2:
        return
    row = db.execute("SELECT keywords FROM fin_categories WHERE id=%s", (category_id,)).fetchone()
    if not row:
        return
    existing = {k.strip() for k in (row['keywords'] or '').split(',') if k.strip()}
    if cp in existing:
        return
    new_kw = (row['keywords'] + ',' + cp) if row['keywords'] else cp
    db.execute("UPDATE fin_categories SET keywords=%s WHERE id=%s", (new_kw, category_id))


# ═══════════════════════════════════════════════════════════════
# 分类
# ═══════════════════════════════════════════════════════════════

@finance_bp.route('/api/finance/categories', methods=['GET'])
def api_list_categories():
    try:
        db = get_db()
        rows = db.execute(
            "SELECT * FROM fin_categories ORDER BY sort_order"
        ).fetchall()
        return ok({"categories": [dict(r) for r in rows]})
    except Exception as e:
        return server_error(e, "list_categories")


@finance_bp.route('/api/finance/categories', methods=['POST'])
def api_create_category():
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    if not name:
        return err("分类名不能为空")
    try:
        db = get_db()
        row = db.execute(
            """INSERT INTO fin_categories (parent_id, name, type, keywords, icon, color, sort_order)
               VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *""",
            (data.get('parent_id', 0), name, data.get('type', 1),
             data.get('keywords', ''), data.get('icon', ''),
             data.get('color', '#00d4ff'), data.get('sort_order', 0))
        ).fetchone()
        db.commit()
        return ok({"category": dict(row)})
    except Exception as e:
        return server_error(e, "create_category")


@finance_bp.route('/api/finance/categories/<int:cat_id>', methods=['PUT'])
def api_update_category(cat_id: int):
    data = request.get_json(silent=True) or {}
    try:
        db = get_db()
        existing = db.execute("SELECT * FROM fin_categories WHERE id=%s", (cat_id,)).fetchone()
        if not existing:
            return err("分类不存在", 404)
        row = db.execute(
            """UPDATE fin_categories SET name=%s, keywords=%s, icon=%s, color=%s,
               sort_order=%s, parent_id=%s WHERE id=%s RETURNING *""",
            (data.get('name', existing['name']),
             data.get('keywords', existing['keywords']),
             data.get('icon', existing['icon']),
             data.get('color', existing['color']),
             data.get('sort_order', existing['sort_order']),
             data.get('parent_id', existing['parent_id']),
             cat_id)
        ).fetchone()
        db.commit()
        return ok({"category": dict(row)})
    except Exception as e:
        return server_error(e, "update_category")


@finance_bp.route('/api/finance/categories/<int:cat_id>/usage', methods=['GET'])
def api_category_usage(cat_id: int):
    """返回某分类下的交易数 + 子分类数"""
    try:
        db = get_db()
        tx = db.execute("SELECT COUNT(*) AS cnt FROM fin_transactions WHERE category_id=%s", (cat_id,)).fetchone()
        children = db.execute("SELECT COUNT(*) AS cnt FROM fin_categories WHERE parent_id=%s", (cat_id,)).fetchone()
        return ok({"transaction_count": tx['cnt'], "child_count": children['cnt']})
    except Exception as e:
        return server_error(e, "category_usage")


@finance_bp.route('/api/finance/categories/<int:cat_id>', methods=['DELETE'])
def api_delete_category(cat_id: int):
    try:
        db = get_db()
        existing = db.execute("SELECT * FROM fin_categories WHERE id=%s", (cat_id,)).fetchone()
        if not existing:
            return err("分类不存在", 404)
        tx_cnt = db.execute("SELECT COUNT(*) AS cnt FROM fin_transactions WHERE category_id=%s", (cat_id,)).fetchone()['cnt']
        # 子分类归零 + 交易置空
        db.execute("UPDATE fin_categories SET parent_id=0 WHERE parent_id=%s", (cat_id,))
        db.execute("UPDATE fin_transactions SET category_id=NULL WHERE category_id=%s", (cat_id,))
        db.execute("DELETE FROM fin_categories WHERE id=%s", (cat_id,))
        db.commit()
        return ok({"deleted": cat_id, "affected_transactions": tx_cnt})
    except Exception as e:
        return server_error(e, "delete_category")


@finance_bp.route('/api/finance/categories/auto', methods=['POST'])
def api_auto_categorize():
    """对未分类交易执行自动归类"""
    try:
        from finance.categorizer import batch_categorize
        result = batch_categorize()
        return ok(result)
    except Exception as e:
        return server_error(e, "auto_categorize")


# ═══════════════════════════════════════════════════════════════
# 账户
# ═══════════════════════════════════════════════════════════════

@finance_bp.route('/api/finance/accounts', methods=['GET'])
def api_list_accounts():
    try:
        db = get_db()
        rows = db.execute(
            "SELECT * FROM fin_accounts ORDER BY sort_order"
        ).fetchall()
        return ok({"accounts": [dict(r) for r in rows]})
    except Exception as e:
        return server_error(e, "list_accounts")


@finance_bp.route('/api/finance/accounts', methods=['POST'])
def api_create_account():
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    if not name:
        return err("账户名不能为空")
    try:
        db = get_db()
        row = db.execute(
            """INSERT INTO fin_accounts (name, source_type, asset_type, account_number, balance, sort_order)
               VALUES (%s, %s, %s, %s, %s, %s) RETURNING *""",
            (name, data.get('source_type', 'bank'),
             data.get('asset_type', 'liquid'),
             data.get('account_number', ''),
             int(float(data.get('balance', 0)) * 100),
             data.get('sort_order', 0))
        ).fetchone()
        db.commit()
        return ok({"account": dict(row)})
    except Exception as e:
        return server_error(e, "create_account")


@finance_bp.route('/api/finance/accounts/<int:acct_id>', methods=['PUT'])
def api_update_account(acct_id: int):
    data = request.get_json(silent=True) or {}
    try:
        db = get_db()
        existing = db.execute("SELECT * FROM fin_accounts WHERE id=%s", (acct_id,)).fetchone()
        if not existing:
            return err("账户不存在", 404)
        balance = existing.get('balance', 0)
        if 'balance' in data:
            balance = int(float(data['balance']) * 100)

        row = db.execute(
            """UPDATE fin_accounts SET name=%s, source_type=%s, asset_type=%s, account_number=%s,
               balance=%s, is_active=%s, sort_order=%s, updated_at=NOW() WHERE id=%s RETURNING *""",
            (data.get('name', existing['name']),
             data.get('source_type', existing['source_type']),
             data.get('asset_type', existing.get('asset_type', 'liquid')),
             data.get('account_number', existing['account_number']),
             balance,
             data.get('is_active', existing['is_active']),
             data.get('sort_order', existing['sort_order']),
             acct_id)
        ).fetchone()
        db.commit()
        return ok({"account": dict(row)})
    except Exception as e:
        return server_error(e, "update_account")


@finance_bp.route('/api/finance/accounts/balances', methods=['GET'])
def api_account_balances():
    """账户余额汇总，按资产类型分组"""
    try:
        db = get_db()
        rows = db.execute(
            "SELECT id, name, source_type, asset_type, balance, is_active FROM fin_accounts WHERE is_active=TRUE"
        ).fetchall()
        accts = []
        liquid = fixed = invest = debt = 0
        for r in rows:
            b = int(r['balance']) if r['balance'] else 0
            at = r.get('asset_type', 'liquid')
            if at == 'liquid': liquid += b
            elif at == 'fixed': fixed += b
            elif at == 'investment': invest += b
            elif at == 'liability': debt += abs(b)
            accts.append({"id": r['id'], "name": r['name'], "source_type": r['source_type'],
                          "asset_type": at, "balance": b})
        return ok({
            "accounts": accts,
            "liquid": liquid, "fixed": fixed, "investment": invest, "liability": debt,
            "total_assets": liquid + fixed + invest,
            "net_worth": liquid + fixed + invest - debt,
        })
    except Exception as e:
        return server_error(e, "balances")

@finance_bp.route('/api/finance/accounts/<int:acct_id>', methods=['DELETE'])
def api_delete_account(acct_id: int):
    try:
        db = get_db()
        existing = db.execute("SELECT * FROM fin_accounts WHERE id=%s", (acct_id,)).fetchone()
        if not existing:
            return err("账户不存在", 404)
        db.execute("UPDATE fin_transactions SET account_id=NULL WHERE account_id=%s", (acct_id,))
        db.execute("DELETE FROM fin_accounts WHERE id=%s", (acct_id,))
        db.commit()
        return ok({"deleted": acct_id})
    except Exception as e:
        return server_error(e, "delete_account")


# ═══════════════════════════════════════════════════════════════
# 交易
# ═══════════════════════════════════════════════════════════════

@finance_bp.route('/api/finance/transactions', methods=['GET'])
def api_list_transactions():
    try:
        db = get_db()
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        start_date = request.args.get('start_date', '')
        end_date = request.args.get('end_date', '')
        category_id = request.args.get('category_id', type=int)
        account_id = request.args.get('account_id', type=int)
        source_type = request.args.get('source_type', '')
        trans_type = request.args.get('type', type=int)
        keyword = request.args.get('keyword', '').strip()
        uncategorized = request.args.get('uncategorized', '')
        duplicates = request.args.get('duplicates', '')
        tag_id = request.args.get('tag_id', type=int)
        sort_by = request.args.get('sort_by', 'trade_date')
        sort_dir = request.args.get('sort_dir', 'desc')

        allowed_sort = {'trade_date', 'amount', 'created_at', 'counterparty'}
        if sort_by not in allowed_sort:
            sort_by = 'trade_date'
        if sort_dir not in ('asc', 'desc'):
            sort_dir = 'desc'

        where = ["t.id > 0"]
        params = []
        sum_params = []

        if start_date:
            where.append("t.trade_date >= %s")
            params.append(start_date)
            sum_params.append(start_date)
        if end_date:
            where.append("t.trade_date <= %s")
            params.append(end_date)
            sum_params.append(end_date)
        if category_id:
            where.append("t.category_id = %s")
            params.append(category_id)
            sum_params.append(category_id)
        if account_id:
            where.append("t.account_id = %s")
            params.append(account_id)
            sum_params.append(account_id)
        if source_type:
            where.append("t.source_type = %s")
            params.append(source_type)
            sum_params.append(source_type)
        if trans_type:
            where.append("t.type = %s")
            params.append(trans_type)
            sum_params.append(trans_type)
        if keyword:
            where.append("(t.counterparty ILIKE %s OR t.description ILIKE %s OR t.remark ILIKE %s)")
            kw = f"%{keyword}%"
            params.extend([kw, kw, kw])
            sum_params.extend([kw, kw, kw])
        if uncategorized == '1':
            where.append("t.category_id IS NULL")
        if duplicates == '1':
            where.append("t.is_duplicate = TRUE")
        if tag_id:
            where.append("t.id IN (SELECT transaction_id FROM fin_transaction_tags WHERE tag_id=%s)")
            params.append(tag_id)
            sum_params.append(tag_id)

        where_sql = " AND ".join(where)

        count_row = db.execute(
            f"SELECT COUNT(*) AS cnt FROM fin_transactions t WHERE {where_sql}",
            params
        ).fetchone()
        total = count_row['cnt']

        # 筛选汇总
        sum_where = " AND ".join(where)
        sum_row = db.execute(
            f"""SELECT
                COALESCE(SUM(CASE WHEN t.type=1 THEN t.amount ELSE 0 END), 0) AS total_expense,
                COALESCE(SUM(CASE WHEN t.type=2 THEN t.amount ELSE 0 END), 0) AS total_income
            FROM fin_transactions t WHERE {sum_where}""",
            sum_params
        ).fetchone()

        rows = db.execute(
            f"""SELECT t.*, c.name AS category_name, c.color AS category_color,
                       a.name AS account_name,
                       COALESCE(array_agg(tt.tag_id) FILTER (WHERE tt.tag_id IS NOT NULL), '{{}}') AS tag_ids
                FROM fin_transactions t
                LEFT JOIN fin_categories c ON t.category_id = c.id
                LEFT JOIN fin_accounts a ON t.account_id = a.id
                LEFT JOIN fin_transaction_tags tt ON t.id = tt.transaction_id
                WHERE {where_sql}
                GROUP BY t.id, c.name, c.color, a.name
                ORDER BY t.{sort_by} {sort_dir}, t.id DESC
                LIMIT %s OFFSET %s""",
            params + [per_page, (page - 1) * per_page]
        ).fetchall()

        return ok({
            "items": [dict(r) for r in rows],
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_expense": int(sum_row['total_expense']),
            "total_income": int(sum_row['total_income']),
        })
    except Exception as e:
        return server_error(e, "list_transactions")


@finance_bp.route('/api/finance/transactions', methods=['POST'])
def api_create_transaction():
    data = request.get_json(silent=True) or {}
    if not data.get('amount'):
        return err("金额不能为空")
    if not data.get('trade_date'):
        return err("日期不能为空")
    try:
        db = get_db()
        amount = int(float(data['amount']) * 100)
        tx_type = data.get('type', 1)
        if amount > 0 and tx_type == 1:
            tx_type = 2  # 正数为收入
        elif amount < 0:
            tx_type = 1  # 负数为支出
            amount = abs(amount)

        row = db.execute(
            """INSERT INTO fin_transactions
               (account_id, category_id, type, amount, trade_date, trade_time,
                counterparty, description, remark, source_type)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (data.get('account_id'), data.get('category_id'), tx_type, amount,
             data['trade_date'], data.get('trade_time', '00:00:00'),
             data.get('counterparty', ''), data.get('description', ''),
             data.get('remark', ''), data.get('source_type', 'manual'))
        ).fetchone()
        db.commit()
        return ok({"transaction": dict(row)})
    except Exception as e:
        return server_error(e, "create_transaction")


@finance_bp.route('/api/finance/transactions/<int:tx_id>', methods=['PUT'])
def api_update_transaction(tx_id: int):
    data = request.get_json(silent=True) or {}
    try:
        db = get_db()
        existing = db.execute(
            "SELECT * FROM fin_transactions WHERE id=%s", (tx_id,)
        ).fetchone()
        if not existing:
            return err("交易不存在", 404)

        amount = existing['amount']
        if 'amount' in data:
            amount = int(float(data['amount']) * 100)

        row = db.execute(
            """UPDATE fin_transactions SET
               account_id=%s, category_id=%s, amount=%s, trade_date=%s,
               trade_time=%s, counterparty=%s, description=%s, remark=%s,
               type=%s, updated_at=NOW()
               WHERE id=%s RETURNING *""",
            (data.get('account_id', existing['account_id']),
             data.get('category_id', existing['category_id']),
             amount,
             data.get('trade_date', existing['trade_date']),
             data.get('trade_time', existing['trade_time']),
             data.get('counterparty', existing['counterparty']),
             data.get('description', existing['description']),
             data.get('remark', existing['remark']),
             data.get('type', existing['type']),
             tx_id)
        ).fetchone()

        # 规则引擎：分类变更时，把商户名记入目标分类关键词
        _learn_counterparty(db,
            data.get('category_id', existing['category_id']),
            data.get('counterparty', existing['counterparty']))

        db.commit()
        return ok({"transaction": dict(row)})
    except Exception as e:
        return server_error(e, "update_transaction")


@finance_bp.route('/api/finance/transactions/<int:tx_id>', methods=['DELETE'])
def api_delete_transaction(tx_id: int):
    try:
        db = get_db()
        existing = db.execute("SELECT * FROM fin_transactions WHERE id=%s", (tx_id,)).fetchone()
        if not existing:
            return err("交易不存在", 404)
        db.execute("DELETE FROM fin_transactions WHERE id=%s", (tx_id,))
        db.commit()
        return ok({"deleted": tx_id})
    except Exception as e:
        return server_error(e, "delete_transaction")


@finance_bp.route('/api/finance/transactions/batch', methods=['POST'])
def api_batch_update():
    """批量修改分类 {ids: [1,2,3], category_id: 5}"""
    data = request.get_json(silent=True) or {}
    ids = data.get('ids', [])
    cat_id = data.get('category_id')
    if not ids or not cat_id:
        return err("ids 和 category_id 不能为空")
    try:
        db = get_db()
        # 先查出所有交易商户名，用于规则引擎学习
        rows = db.execute(
            "SELECT id, counterparty FROM fin_transactions WHERE id = ANY(%s)",
            (ids,)
        ).fetchall()
        counterparts = set(r['counterparty'] for r in rows if r['counterparty'])

        db.execute(
            "UPDATE fin_transactions SET category_id=%s, updated_at=NOW() WHERE id = ANY(%s)",
            (cat_id, ids)
        )
        # 规则引擎：每个商户名记入目标分类关键词
        for cp in counterparts:
            _learn_counterparty(db, cat_id, cp)
        db.commit()
        return ok({"updated": len(ids)})
    except Exception as e:
        return server_error(e, "batch_update")


@finance_bp.route('/api/finance/transactions/batch-delete', methods=['POST'])
def api_batch_delete():
    data = request.get_json(silent=True) or {}
    ids = data.get('ids', [])
    if not ids:
        return err("ids 不能为空")
    try:
        db = get_db()
        db.execute("DELETE FROM fin_transactions WHERE id = ANY(%s)", (ids,))
        db.commit()
        return ok({"deleted": len(ids)})
    except Exception as e:
        return server_error(e, "batch_delete")


# ═══════════════════════════════════════════════════════════════
# 预算
# ═══════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════
# 定时收支
# ═══════════════════════════════════════════════════════════════

@finance_bp.route('/api/finance/recurring', methods=['GET'])
def api_list_recurring():
    try:
        db = get_db()
        rows = db.execute(
            """SELECT r.*, c.name AS category_name, c.color AS category_color,
                      a.name AS account_name
               FROM fin_recurring r
               LEFT JOIN fin_categories c ON r.category_id = c.id
               LEFT JOIN fin_accounts a ON r.account_id = a.id
               ORDER BY r.is_active DESC, r.next_date"""
        ).fetchall()
        return ok({"items": [dict(r) for r in rows]})
    except Exception as e:
        return server_error(e, "list_recurring")


@finance_bp.route('/api/finance/recurring', methods=['POST'])
def api_create_recurring():
    data = request.get_json(silent=True) or {}
    if not data.get('name') or not data.get('amount'):
        return err("名称和金额不能为空")
    try:
        db = get_db()
        amount = int(float(data['amount']) * 100)
        row = db.execute(
            """INSERT INTO fin_recurring
               (category_id, account_id, type, amount, name, frequency, day_of_month, next_date)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (data.get('category_id'), data.get('account_id'), data.get('type', 1),
             amount, data['name'], data.get('frequency', 'monthly'),
             data.get('day_of_month', 1), data.get('next_date'))
        ).fetchone()
        db.commit()
        return ok({"item": dict(row)})
    except Exception as e:
        return server_error(e, "create_recurring")


@finance_bp.route('/api/finance/recurring/<int:rec_id>', methods=['PUT'])
def api_update_recurring(rec_id: int):
    data = request.get_json(silent=True) or {}
    try:
        db = get_db()
        e = db.execute("SELECT * FROM fin_recurring WHERE id=%s", (rec_id,)).fetchone()
        if not e: return err("不存在", 404)
        amount = int(float(data.get('amount', e['amount'] / 100)) * 100)
        row = db.execute(
            """UPDATE fin_recurring SET name=%s, amount=%s, frequency=%s,
               day_of_month=%s, next_date=%s, category_id=%s, account_id=%s,
               is_active=%s, updated_at=NOW()
               WHERE id=%s RETURNING *""",
            (data.get('name', e['name']), amount, data.get('frequency', e['frequency']),
             data.get('day_of_month', e['day_of_month']), data.get('next_date', e['next_date']),
             data.get('category_id', e['category_id']), data.get('account_id', e['account_id']),
             data.get('is_active', e['is_active']), rec_id)
        ).fetchone()
        db.commit()
        return ok({"item": dict(row)})
    except Exception as e:
        return server_error(e, "update_recurring")


@finance_bp.route('/api/finance/recurring/<int:rec_id>/backfill', methods=['POST'])
def api_backfill_recurring(rec_id: int):
    """补录：preview=true 返回预览列表，preview=false 执行插入"""
    data = request.get_json(silent=True) or {}
    months = data.get('months', 12)
    items = data.get('items')  # 前端修改后的数据，有此参数则直接入库

    try:
        db = get_db()
        rec = db.execute("SELECT * FROM fin_recurring WHERE id=%s", (rec_id,)).fetchone()
        if not rec: return err("不存在", 404)

        # 生成预览
        if not items:
            preview = []
            for m in range(months, 0, -1):
                now = datetime.now()
                y, mo = now.year, now.month
                mo -= m - 1
                while mo <= 0: mo += 12; y -= 1
                trade_date = f"{y}-{mo:02d}-{min(rec['day_of_month'],28):02d}"
                amount_yuan = round(rec['amount'] / 100, 2)
                preview.append({
                    "date": trade_date,
                    "amount": amount_yuan,
                    "name": rec['name'],
                    "type": rec['type'],
                })
            return ok({"preview": preview})

        # 确认入库
        count = 0
        for item in items:
            trade_date = item['date']
            amount = int(float(item['amount']) * 100)
            existing = db.execute(
                "SELECT id FROM fin_transactions WHERE counterparty=%s AND trade_date=%s",
                (rec['name'], trade_date)
            ).fetchone()
            if existing: continue
            db.execute(
                """INSERT INTO fin_transactions
                   (account_id, category_id, type, amount, trade_date, counterparty, description, source_type, categorized_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,'recurring','auto')""",
                (rec['account_id'], rec['category_id'], rec['type'], amount,
                 trade_date, rec['name'], rec['name'])
            )
            count += 1
        db.commit()
        return ok({"created": count})
    except Exception as e:
        return server_error(e, "backfill")


@finance_bp.route('/api/finance/recurring/<int:rec_id>', methods=['DELETE'])
def api_delete_recurring(rec_id: int):
    try:
        db = get_db()
        db.execute("DELETE FROM fin_recurring WHERE id=%s", (rec_id,))
        db.commit()
        return ok({"deleted": rec_id})
    except Exception as e:
        return server_error(e, "delete_recurring")


@finance_bp.route('/api/finance/recurring/execute', methods=['POST'])
def api_execute_recurring():
    """执行到期的定时交易——把本月到期的插入 fin_transactions 并更新 next_date"""
    try:
        db = get_db()
        today = datetime.now().date()
        rows = db.execute(
            "SELECT * FROM fin_recurring WHERE is_active=TRUE AND next_date <= %s",
            (today,)
        ).fetchall()

        count = 0
        for r in rows:
            db.execute(
                """INSERT INTO fin_transactions
                   (account_id, category_id, type, amount, trade_date, counterparty, description, source_type, categorized_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,'recurring','auto')""",
                (r['account_id'], r['category_id'], r['type'], r['amount'],
                 today, r['name'], r['name'])
            )
            # 更新下次执行日期
            if r['frequency'] == 'monthly':
                nm = today.month + 1; ny = today.year
                if nm > 12: nm = 1; ny += 1
                next_date = datetime(ny, nm, min(r['day_of_month'], 28), 0, 0).date()
                db.execute("UPDATE fin_recurring SET next_date=%s WHERE id=%s", (next_date, r['id']))
            count += 1

        db.commit()
        return ok({"executed": count})
    except Exception as e:
        return server_error(e, "execute_recurring")


@finance_bp.route('/api/finance/recurring/upcoming', methods=['GET'])
def api_upcoming_recurring():
    """7天内到期的定时收支"""
    try:
        db = get_db()
        from datetime import date
        today = date.today()
        end = today + __import__('datetime').timedelta(days=7)
        rows = db.execute(
            """SELECT r.*, c.name AS category_name FROM fin_recurring r
               LEFT JOIN fin_categories c ON r.category_id = c.id
               WHERE r.is_active=TRUE AND r.next_date BETWEEN %s AND %s
               ORDER BY r.next_date""",
            (today, end)
        ).fetchall()
        return ok({"items": [dict(r) for r in rows]})
    except Exception as e:
        return server_error(e, "upcoming")


# ═══════════════════════════════════════════════════════════════
# 标签
# ═══════════════════════════════════════════════════════════════

@finance_bp.route('/api/finance/tags', methods=['GET'])
def api_list_tags():
    try:
        db = get_db()
        rows = db.execute("SELECT * FROM fin_tags ORDER BY name").fetchall()
        return ok({"tags": [dict(r) for r in rows]})
    except Exception as e: return server_error(e, "list_tags")

@finance_bp.route('/api/finance/tags', methods=['POST'])
def api_create_tag():
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    if not name: return err("标签名不能为空")
    try:
        db = get_db()
        row = db.execute("INSERT INTO fin_tags (name, color) VALUES (%s,%s) ON CONFLICT (name) DO UPDATE SET name=EXCLUDED.name RETURNING *", (name, data.get('color', '#00d4ff'))).fetchone()
        db.commit()
        return ok({"tag": dict(row)})
    except Exception as e: return server_error(e, "create_tag")

@finance_bp.route('/api/finance/tags/<int:tag_id>', methods=['DELETE'])
def api_delete_tag(tag_id: int):
    try:
        db = get_db()
        db.execute("DELETE FROM fin_tags WHERE id=%s", (tag_id,))
        db.commit()
        return ok({"deleted": tag_id})
    except Exception as e: return server_error(e, "delete_tag")

@finance_bp.route('/api/finance/transactions/<int:tx_id>/tags', methods=['POST'])
def api_set_transaction_tags(tx_id: int):
    """设置单条交易的标签 {tag_ids: [1,2,3]}"""
    data = request.get_json(silent=True) or {}
    tag_ids = data.get('tag_ids', [])
    try:
        db = get_db()
        db.execute("DELETE FROM fin_transaction_tags WHERE transaction_id=%s", (tx_id,))
        for tid in tag_ids:
            db.execute("INSERT INTO fin_transaction_tags (transaction_id, tag_id) VALUES (%s,%s) ON CONFLICT DO NOTHING", (tx_id, tid))
        db.commit()
        return ok({"tag_ids": tag_ids})
    except Exception as e: return server_error(e, "set_tags")


@finance_bp.route('/api/finance/transactions/batch-tags', methods=['POST'])
def api_batch_set_tags():
    """批量设置标签 {ids: [1,2,3], tag_ids: [1,2], mode: 'set'|'add'}"""
    data = request.get_json(silent=True) or {}
    tx_ids = data.get('ids', [])
    tag_ids = data.get('tag_ids', [])
    mode = data.get('mode', 'set')
    if not tx_ids or not tag_ids:
        return err("ids 和 tag_ids 不能为空")
    try:
        db = get_db()
        if mode == 'set':
            db.execute("DELETE FROM fin_transaction_tags WHERE transaction_id = ANY(%s)", (tx_ids,))
        rows = [(tx_id, tid) for tx_id in tx_ids for tid in tag_ids]
        db.executemany(
            "INSERT INTO fin_transaction_tags (transaction_id, tag_id) VALUES %s ON CONFLICT DO NOTHING",
            rows
        )
        db.commit()
        return ok({"affected": len(tx_ids)})
    except Exception as e:
        db.rollback()
        return server_error(e, "batch_set_tags")


@finance_bp.route('/api/finance/budgets', methods=['GET'])
def api_list_budgets():
    """年度预算：month=0 为年度总额，YTD 已花"""
    try:
        db = get_db()
        year = request.args.get('year', type=int, default=datetime.now().year)
        rows = db.execute(
            """SELECT b.*, c.name AS category_name, c.color AS category_color
               FROM fin_budgets b
               JOIN fin_categories c ON c.id = b.category_id
               WHERE b.year=%s AND b.month=0
               ORDER BY c.sort_order""",
            (year,)
        ).fetchall()

        now = datetime.now()
        cur_month = now.month if now.year == year else 12
        budgets = []
        for r in rows:
            b = dict(r)
            # YTD 已花（1月到当前月）
            cat_type = r['type'] if 'type' in r.keys() else db.execute(
                "SELECT type FROM fin_categories WHERE id=%s", (r['category_id'],)
            ).fetchone()['type']
            spent_row = db.execute(
                """SELECT COALESCE(SUM(amount), 0) AS spent
                   FROM fin_transactions
                   WHERE category_id=%s AND type=%s AND is_duplicate=FALSE
                   AND EXTRACT(YEAR FROM trade_date)=%s
                   AND EXTRACT(MONTH FROM trade_date) BETWEEN 1 AND %s""",
                (r['category_id'], cat_type, year, cur_month)
            ).fetchone()
            spent = int(spent_row['spent'])
            remaining = b['amount'] - spent
            months_left = 12 - cur_month
            monthly_needed = remaining // max(months_left, 1) if remaining > 0 else 0
            b['spent'] = spent
            b['remaining'] = remaining
            b['pct_used'] = round(spent / b['amount'] * 100, 1) if b['amount'] > 0 else 0
            b['monthly_needed'] = monthly_needed
            b['months_left'] = months_left
            budgets.append(b)

        return ok({"budgets": budgets, "year": year, "cur_month": cur_month})
    except Exception as e:
        return server_error(e, "list_budgets")


@finance_bp.route('/api/finance/budgets', methods=['POST'])
def api_create_budget():
    """创建年度预算（month=0）"""
    data = request.get_json(silent=True) or {}
    category_id = data.get('category_id')
    year = data.get('year', datetime.now().year)
    amount = int(float(data.get('amount', 0)) * 100)

    if not category_id: return err("分类不能为空")
    if amount <= 0: return err("预算金额必须大于0")

    try:
        db = get_db()
        row = db.execute(
            """INSERT INTO fin_budgets (category_id, year, month, amount, alert_pct)
               VALUES (%s,%s,0,%s,%s)
               ON CONFLICT (category_id, year, month)
               DO UPDATE SET amount=%s, alert_pct=%s
               RETURNING *""",
            (category_id, year, amount, data.get('alert_pct', 80),
             amount, data.get('alert_pct', 80))
        ).fetchone()
        db.commit()
        return ok({"budget": dict(row)})
    except Exception as e:
        return server_error(e, "create_budget")


@finance_bp.route('/api/finance/budgets/<int:budget_id>', methods=['DELETE'])
def api_delete_budget(budget_id: int):
    try:
        db = get_db()
        db.execute("DELETE FROM fin_budgets WHERE id=%s", (budget_id,))
        db.commit()
        return ok({"deleted": budget_id})
    except Exception as e:
        return server_error(e, "delete_budget")


@finance_bp.route('/api/finance/budgets/copy', methods=['POST'])
def api_copy_budgets():
    """复制上月预算到当前月"""
    data = request.get_json(silent=True) or {}
    from_year = data.get('from_year')
    from_month = data.get('from_month')
    to_year = data.get('to_year')
    to_month = data.get('to_month')
    rollover = data.get('rollover', False)

    if not all([from_year, from_month, to_year, to_month]):
        return err("必须指定来源和目标年月")

    try:
        db = get_db()
        rows = db.execute(
            "SELECT * FROM fin_budgets WHERE year=%s AND month=%s",
            (from_year, from_month)
        ).fetchall()

        count = 0
        total_rollover = 0
        for r in rows:
            new_amount = r['amount']
            if rollover:
                # 计算上月剩余
                spent = db.execute(
                    """SELECT COALESCE(SUM(amount), 0) AS s FROM fin_transactions
                       WHERE category_id=%s AND type=1 AND is_duplicate=FALSE
                       AND EXTRACT(YEAR FROM trade_date)=%s AND EXTRACT(MONTH FROM trade_date)=%s""",
                    (r['category_id'], from_year, from_month)
                ).fetchone()
                remaining = max(0, r['amount'] - int(spent['s']))
                new_amount = r['amount'] + remaining
                total_rollover += remaining

            db.execute(
                """INSERT INTO fin_budgets (category_id, year, month, amount, alert_pct)
                   VALUES (%s,%s,%s,%s,%s)
                   ON CONFLICT (category_id, year, month)
                   DO UPDATE SET amount=%s, alert_pct=%s""",
                (r['category_id'], to_year, to_month, new_amount, r['alert_pct'],
                 new_amount, r['alert_pct'])
            )
            count += 1
        db.commit()
        return ok({"copied": count, "rollover_total": total_rollover})
    except Exception as e:
        return server_error(e, "copy_budgets")
