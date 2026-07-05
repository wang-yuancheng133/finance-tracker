# -*- coding: utf-8 -*-
"""Finance API — 分析统计与预测"""

import csv
import io
import logging
from datetime import datetime
from flask import Blueprint, request, Response
from db import get_db
from helpers import ok, err, server_error

logger = logging.getLogger(__name__)

finance_analysis_bp = Blueprint('finance_analysis', __name__)


# ═══════════════════════════════════════════════════════════════
# 仪表盘汇总
# ═══════════════════════════════════════════════════════════════

@finance_analysis_bp.route('/api/finance/analysis/summary', methods=['GET'])
def api_summary():
    """当月概览，支持 ?year=2026&month=7"""
    try:
        db = get_db()
        now = datetime.now()
        year = request.args.get('year', now.year, type=int)
        month = request.args.get('month', now.month, type=int)
        prev_month = month - 1 if month > 1 else 12
        prev_year = year if month > 1 else year - 1

        # 本月
        cur_row = db.execute(
            """SELECT
               COALESCE(SUM(CASE WHEN type=1 THEN amount ELSE 0 END), 0) AS expense,
               COALESCE(SUM(CASE WHEN type=2 THEN amount ELSE 0 END), 0) AS income
               FROM fin_transactions
               WHERE is_duplicate=FALSE
               AND EXTRACT(YEAR FROM trade_date)=%s
               AND EXTRACT(MONTH FROM trade_date)=%s""",
            (year, month)
        ).fetchone()

        # 上月
        prev_row = db.execute(
            """SELECT COALESCE(SUM(CASE WHEN type=1 THEN amount ELSE 0 END), 0) AS expense
               FROM fin_transactions
               WHERE is_duplicate=FALSE
               AND EXTRACT(YEAR FROM trade_date)=%s
               AND EXTRACT(MONTH FROM trade_date)=%s""",
            (prev_year, prev_month)
        ).fetchone()

        cur_expense = int(cur_row['expense'])
        cur_income = int(cur_row['income'])
        prev_expense = int(prev_row['expense'])
        mom_change = round((cur_expense - prev_expense) / prev_expense * 100, 1) if prev_expense > 0 else 0

        # 本月交易天数
        days_row = db.execute(
            """SELECT COUNT(DISTINCT trade_date) AS days
               FROM fin_transactions
               WHERE is_duplicate=FALSE AND type=1
               AND EXTRACT(YEAR FROM trade_date)=%s
               AND EXTRACT(MONTH FROM trade_date)=%s""",
            (year, month)
        ).fetchone()
        days = days_row['days'] or 1

        avg_daily = cur_expense // days if days > 0 else 0

        # 最大支出分类
        top_cat = db.execute(
            """SELECT c.name, COALESCE(SUM(t.amount), 0) AS total
               FROM fin_transactions t
               JOIN fin_categories c ON c.id = t.category_id
               WHERE t.is_duplicate=FALSE AND t.type=1
               AND EXTRACT(YEAR FROM t.trade_date)=%s
               AND EXTRACT(MONTH FROM t.trade_date)=%s
               GROUP BY c.name
               ORDER BY total DESC LIMIT 1""",
            (year, month)
        ).fetchone()

        top_cat_name = top_cat['name'] if top_cat else ''
        top_cat_amount = int(top_cat['total']) if top_cat else 0
        top_cat_pct = round(top_cat_amount / cur_expense * 100, 1) if cur_expense > 0 else 0

        return ok({
            "month_expense": cur_expense,
            "month_income": cur_income,
            "balance": cur_income - cur_expense,
            "mom_change": mom_change,
            "avg_daily_expense": avg_daily,
            "top_category": {
                "name": top_cat_name,
                "amount": top_cat_amount,
                "pct": top_cat_pct,
            },
            "year": year,
            "month": month,
        })
    except Exception as e:
        return server_error(e, "summary")


@finance_analysis_bp.route('/api/finance/analysis/monthly', methods=['GET'])
def api_monthly():
    """月度消费趋势（最近12个月）"""
    try:
        db = get_db()
        rows = db.execute(
            """SELECT
               to_char(trade_date, 'YYYY-MM') AS period,
               COALESCE(SUM(CASE WHEN type=1 THEN amount ELSE 0 END), 0) AS expense,
               COALESCE(SUM(CASE WHEN type=2 THEN amount ELSE 0 END), 0) AS income
               FROM fin_transactions
               WHERE is_duplicate=FALSE
               AND trade_date >= (CURRENT_DATE - INTERVAL '12 months')
               GROUP BY period
               ORDER BY period"""
        ).fetchall()
        return ok({"monthly": [dict(r) for r in rows]})
    except Exception as e:
        return server_error(e, "monthly")


@finance_analysis_bp.route('/api/finance/analysis/by-category', methods=['GET'])
def api_by_category():
    """本月分类支出占比"""
    try:
        db = get_db()
        year = request.args.get('year', type=int, default=datetime.now().year)
        month = request.args.get('month', type=int, default=datetime.now().month)
        rows = db.execute(
            """SELECT c.id AS category_id, c.name AS category_name, c.color AS category_color,
                      COALESCE(SUM(t.amount), 0) AS amount
               FROM fin_transactions t
               JOIN fin_categories c ON c.id = t.category_id
               WHERE t.is_duplicate=FALSE AND t.type=1
               AND EXTRACT(YEAR FROM t.trade_date)=%s
               AND EXTRACT(MONTH FROM t.trade_date)=%s
               GROUP BY c.id, c.name, c.color
               ORDER BY amount DESC""",
            (year, month)
        ).fetchall()

        total = sum(int(r['amount']) for r in rows)
        items = []
        for r in rows:
            amt = int(r['amount'])
            items.append({
                "category_id": r['category_id'],
                "category_name": r['category_name'],
                "category_color": r['category_color'],
                "amount": amt,
                "pct": round(amt / total * 100, 1) if total > 0 else 0,
            })

        return ok({
            "items": items,
            "total": total,
            "year": year,
            "month": month,
        })
    except Exception as e:
        return server_error(e, "by_category")


@finance_analysis_bp.route('/api/finance/analysis/recent', methods=['GET'])
def api_recent():
    """最近 N 笔交易"""
    try:
        db = get_db()
        limit = request.args.get('limit', 10, type=int)
        rows = db.execute(
            """SELECT t.*, c.name AS category_name, c.color AS category_color,
                      a.name AS account_name
               FROM fin_transactions t
               LEFT JOIN fin_categories c ON t.category_id = c.id
               LEFT JOIN fin_accounts a ON t.account_id = a.id
               WHERE t.is_duplicate=FALSE
               ORDER BY t.trade_date DESC, t.id DESC
               LIMIT %s""",
            (limit,)
        ).fetchall()
        return ok({"items": [dict(r) for r in rows]})
    except Exception as e:
        return server_error(e, "recent")


# ═══════════════════════════════════════════════════════════════
# 预测
# ═══════════════════════════════════════════════════════════════

@finance_analysis_bp.route('/api/finance/analysis/prediction', methods=['GET'])
def api_prediction():
    """获取缓存的预测数据"""
    try:
        db = get_db()
        row = db.execute(
            """SELECT result_json, generated_at FROM fin_predictions
               WHERE prediction_type='monthly'
               ORDER BY generated_at DESC LIMIT 1"""
        ).fetchone()

        if not row:
            return ok({"predictions": [], "trend": "flat", "stale": True,
                       "hint": "数据不足，至少需要3个月的历史数据"})

        data = row['result_json']
        if isinstance(data, str):
            data = __import__('json').loads(data)
        stale = True
        if isinstance(data, dict) and data.get('predictions'):
            try:
                from datetime import timezone
                stale = (datetime.now(timezone.utc) - row['generated_at']).days > 7
            except Exception:
                stale = False  # 算不了就算不 stale
        return ok({
            "predictions": data.get('predictions', []) if isinstance(data, dict) else [],
            "trend": data.get('trend', 'flat') if isinstance(data, dict) else 'flat',
            "generated_at": str(row['generated_at']),
            "stale": stale,
        })
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("prediction GET failed: %s", e)
        return ok({"predictions": [], "trend": "flat", "stale": True, "hint": str(e)})


@finance_analysis_bp.route('/api/finance/analysis/category-detail', methods=['GET'])
def api_category_detail():
    """某分类某月的交易明细 ?category_id=&year=&month=&sort_by=date|amount&sort_dir=asc|desc"""
    try:
        db = get_db()
        cat_id = request.args.get('category_id', type=int)
        year = request.args.get('year', type=int, default=datetime.now().year)
        month = request.args.get('month', type=int, default=datetime.now().month)
        sort_by = request.args.get('sort_by', 'trade_date')
        sort_dir = request.args.get('sort_dir', 'desc')
        if sort_by not in ('trade_date', 'amount'): sort_by = 'trade_date'
        if sort_dir not in ('asc', 'desc'): sort_dir = 'desc'

        rows = db.execute(
            f"""SELECT t.*, c.name AS category_name, a.name AS account_name
                FROM fin_transactions t
                LEFT JOIN fin_categories c ON t.category_id = c.id
                LEFT JOIN fin_accounts a ON t.account_id = a.id
                WHERE t.category_id=%s AND EXTRACT(YEAR FROM t.trade_date)=%s
                AND EXTRACT(MONTH FROM t.trade_date)=%s AND t.is_duplicate=FALSE
                ORDER BY {sort_by} {sort_dir}""",
            (cat_id, year, month)
        ).fetchall()
        return ok({"items": [dict(r) for r in rows]})
    except Exception as e:
        return server_error(e, "category_detail")


@finance_analysis_bp.route('/api/finance/analysis/snapshot', methods=['GET'])
def api_snapshot():
    """收支快照：每月收入/支出/结余"""
    try:
        db = get_db()
        rows = db.execute(
            """SELECT to_char(trade_date, 'YYYY-MM') AS period,
                      COALESCE(SUM(CASE WHEN type=1 THEN amount ELSE 0 END), 0) AS expense,
                      COALESCE(SUM(CASE WHEN type=2 THEN amount ELSE 0 END), 0) AS income
               FROM fin_transactions WHERE is_duplicate=FALSE
               AND trade_date >= (CURRENT_DATE - INTERVAL '12 months')
               GROUP BY period ORDER BY period"""
        ).fetchall()
        items = [{"period": r['period'], "expense": int(r['expense']), "income": int(r['income']),
                  "surplus": int(r['income']) - int(r['expense'])} for r in rows]
        return ok({"items": items})
    except Exception as e: return server_error(e, "snapshot")


@finance_analysis_bp.route('/api/finance/analysis/networth', methods=['GET'])
def api_networth():
    """净值曲线：每月总资产/总负债/净资产"""
    try:
        db = get_db()
        rows = db.execute(
            """SELECT year, month, total_assets, total_liabilities, total_balance FROM fin_balance_snapshots ORDER BY year, month"""
        ).fetchall()
        # auto-generate current month
        if not rows:
            from datetime import datetime
            now = datetime.now()
            assets = db.execute("SELECT COALESCE(SUM(balance),0) AS t FROM fin_accounts WHERE is_active=TRUE AND asset_type!='liability'").fetchone()
            liabilities = db.execute("SELECT COALESCE(SUM(balance),0) AS t FROM fin_accounts WHERE is_active=TRUE AND asset_type='liability'").fetchone()
            ta = int(assets['t']); tl = int(liabilities['t'])
            db.execute("INSERT INTO fin_balance_snapshots (year, month, total_assets, total_liabilities, total_balance) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                       (now.year, now.month, ta, tl, ta-tl))
            db.commit()
            rows = db.execute("SELECT year, month, total_assets, total_liabilities, total_balance FROM fin_balance_snapshots ORDER BY year, month").fetchall()
        items = [{"period": f"{r['year']}-{r['month']:02d}", "total_assets": int(r['total_assets']), "total_liabilities": int(r['total_liabilities']), "net_worth": int(r['total_balance'])} for r in rows]
        return ok({"items": items})
    except Exception as e: return server_error(e, "networth")


@finance_analysis_bp.route('/api/finance/analysis/networth/save', methods=['POST'])
def api_save_networth():
    """保存本月净值快照（总资产/总负债/净资产）"""
    try:
        db = get_db()
        from datetime import datetime
        now = datetime.now()
        assets = db.execute("SELECT COALESCE(SUM(balance),0) AS t FROM fin_accounts WHERE is_active=TRUE AND asset_type!='liability'").fetchone()
        liabilities = db.execute("SELECT COALESCE(SUM(balance),0) AS t FROM fin_accounts WHERE is_active=TRUE AND asset_type='liability'").fetchone()
        ta = int(assets['t']); tl = int(liabilities['t']); nw = ta - tl
        db.execute("INSERT INTO fin_balance_snapshots (year, month, total_assets, total_liabilities, total_balance) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (year,month) DO UPDATE SET total_assets=%s, total_liabilities=%s, total_balance=%s",
                   (now.year, now.month, ta, tl, nw, ta, tl, nw))
        db.commit()
        return ok({"saved": True, "total_assets": ta, "total_liabilities": tl, "net_worth": nw})
    except Exception as e: return server_error(e, "save_networth")


@finance_analysis_bp.route('/api/finance/analysis/merchants', methods=['GET'])
def api_merchants():
    """商户消费排行 ?year=&month= (不传=全部) &limit=20"""
    try:
        db = get_db()
        year = request.args.get('year', type=int)
        month = request.args.get('month', type=int)
        limit = request.args.get('limit', 20, type=int)

        where = "WHERE type=1 AND is_duplicate=FALSE"
        params = []
        if year:
            where += " AND EXTRACT(YEAR FROM trade_date)=%s"
            params.append(year)
        if month:
            where += " AND EXTRACT(MONTH FROM trade_date)=%s"
            params.append(month)

        rows = db.execute(
            f"""SELECT counterparty, SUM(amount) AS total, COUNT(*) AS cnt,
                       MIN(trade_date) AS first_date, MAX(trade_date) AS last_date
                FROM fin_transactions {where}
                GROUP BY counterparty
                ORDER BY total DESC LIMIT %s""",
            params + [limit]
        ).fetchall()
        items = [{"counterparty": r['counterparty'] or '未知', "total": int(r['total']), "count": int(r['cnt']),
                  "first": str(r['first_date']), "last": str(r['last_date'])} for r in rows]
        return ok({"items": items, "year": year, "month": month})
    except Exception as e:
        return server_error(e, "merchants")


@finance_analysis_bp.route('/api/finance/analysis/merchant-detail', methods=['GET'])
def api_merchant_detail():
    """某商户的所有交易 ?counterparty= &year= &month="""
    try:
        db = get_db()
        cp = request.args.get('counterparty', '').strip()
        if not cp: return err("商户名不能为空")
        year = request.args.get('year', type=int)
        month = request.args.get('month', type=int)

        where = "WHERE counterparty=%s AND is_duplicate=FALSE"
        params = [cp]
        if year:
            where += " AND EXTRACT(YEAR FROM trade_date)=%s"
            params.append(year)
        if month:
            where += " AND EXTRACT(MONTH FROM trade_date)=%s"
            params.append(month)

        rows = db.execute(
            f"""SELECT t.*, c.name AS category_name, a.name AS account_name
                FROM fin_transactions t
                LEFT JOIN fin_categories c ON t.category_id = c.id
                LEFT JOIN fin_accounts a ON t.account_id = a.id
                {where} ORDER BY t.trade_date DESC LIMIT 100""",
            params
        ).fetchall()
        return ok({"items": [dict(r) for r in rows]})
    except Exception as e:
        return server_error(e, "merchant_detail")


@finance_analysis_bp.route('/api/finance/analysis/yoy', methods=['GET'])
def api_yoy():
    """同比：本月 vs 去年同月 ?year=&month="""
    try:
        db = get_db()
        now = datetime.now()
        year = request.args.get('year', now.year, type=int)
        month = request.args.get('month', now.month, type=int)
        ly = year - 1

        def get_month(y, m):
            row = db.execute(
                """SELECT
                   COALESCE(SUM(CASE WHEN type=1 THEN amount ELSE 0 END), 0) AS expense,
                   COALESCE(SUM(CASE WHEN type=2 THEN amount ELSE 0 END), 0) AS income
                   FROM fin_transactions WHERE is_duplicate=FALSE
                   AND EXTRACT(YEAR FROM trade_date)=%s
                   AND EXTRACT(MONTH FROM trade_date)=%s""",
                (y, m)
            ).fetchone()
            return int(row['expense']), int(row['income'])

        cur_exp, cur_inc = get_month(year, month)
        prev_exp, prev_inc = get_month(ly, month)

        def pct(cur, prev):
            return round((cur - prev) / prev * 100, 1) if prev > 0 else 0

        # 分类同比
        cat_rows = db.execute(
            """SELECT c.id, c.name, c.color,
                      COALESCE(SUM(CASE WHEN EXTRACT(YEAR FROM t.trade_date)=%s THEN t.amount ELSE 0 END), 0) AS cur_amt,
                      COALESCE(SUM(CASE WHEN EXTRACT(YEAR FROM t.trade_date)=%s THEN t.amount ELSE 0 END), 0) AS prev_amt
               FROM fin_categories c
               LEFT JOIN fin_transactions t ON t.category_id=c.id AND t.type=1 AND t.is_duplicate=FALSE
                   AND EXTRACT(MONTH FROM t.trade_date)=%s
                   AND EXTRACT(YEAR FROM t.trade_date) IN (%s, %s)
               GROUP BY c.id, c.name, c.color
               HAVING COALESCE(SUM(t.amount), 0) > 0
               ORDER BY cur_amt DESC""",
            (year, ly, month, year, ly)
        ).fetchall()

        cats = []
        for r in cat_rows:
            cur_amt = int(r['cur_amt'])
            prev_amt = int(r['prev_amt'])
            cats.append({
                "category_id": r['id'], "category_name": r['name'], "category_color": r['color'],
                "cur_amount": cur_amt, "prev_amount": prev_amt,
                "change_pct": pct(cur_amt, prev_amt),
            })

        return ok({
            "year": year, "month": month, "prev_year": ly,
            "cur_expense": cur_exp, "cur_income": cur_inc,
            "prev_expense": prev_exp, "prev_income": prev_inc,
            "expense_yoy": pct(cur_exp, prev_exp),
            "income_yoy": pct(cur_inc, prev_inc),
            "categories": cats,
        })
    except Exception as e:
        return server_error(e, "yoy")


@finance_analysis_bp.route('/api/finance/analysis/prediction/refresh', methods=['POST'])
def api_refresh_prediction():
    """强制刷新预测"""
    try:
        from finance.predictor import generate_prediction
        db = get_db()
        result = generate_prediction(db)
        return ok({"predictions": result['predictions'], "trend": result['trend']})
    except ImportError:
        return err("预测模块需要安装 prophet 依赖")
    except Exception as e:
        return server_error(e, "refresh_prediction")


# ═══════════════════════════════════════════════════════════════
# 数据导出
# ═══════════════════════════════════════════════════════════════

EXPORT_COLS = [
    "trade_date", "type", "amount", "counterparty", "description",
    "category_name", "account_name", "source_type", "remark", "trade_time",
]

EXPORT_HEADERS = [
    "日期", "类型", "金额(元)", "商户", "描述",
    "分类", "账户", "来源", "备注", "交易时间",
]

@finance_analysis_bp.route('/api/finance/export/csv', methods=['GET'])
def api_export_csv():
    """导出交易记录为 CSV"""
    try:
        db = get_db()
        year = request.args.get('year', type=int)
        month = request.args.get('month', type=int)
        start_date = request.args.get('start_date', '')
        end_date = request.args.get('end_date', '')

        where = ["is_duplicate=FALSE"]
        params = []
        if year:
            where.append("EXTRACT(YEAR FROM trade_date)=%s")
            params.append(year)
        if month:
            where.append("EXTRACT(MONTH FROM trade_date)=%s")
            params.append(month)
        if start_date:
            where.append("trade_date >= %s")
            params.append(start_date)
        if end_date:
            where.append("trade_date <= %s")
            params.append(end_date)

        rows = db.execute(
            f"""SELECT t.trade_date, t.type, t.amount, t.counterparty, t.description,
                       c.name AS category_name, a.name AS account_name,
                       t.source_type, t.remark, t.trade_time
                FROM fin_transactions t
                LEFT JOIN fin_categories c ON t.category_id = c.id
                LEFT JOIN fin_accounts a ON t.account_id = a.id
                WHERE {' AND '.join(where)}
                ORDER BY t.trade_date DESC, t.id DESC""",
            params
        ).fetchall()

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(EXPORT_HEADERS)
        for r in rows:
            d = dict(r)
            writer.writerow([
                str(d.get('trade_date', '')),
                "支出" if d['type'] == 1 else "收入",
                f"{(d['amount'] or 0)/100:.2f}",
                d.get('counterparty', '') or '',
                d.get('description', '') or '',
                d.get('category_name', '') or '',
                d.get('account_name', '') or '',
                d.get('source_type', '') or '',
                d.get('remark', '') or '',
                str(d.get('trade_time', '') or ''),
            ])

        output = buf.getvalue()
        buf.close()

        filename = f"finance_export_{year or 'all'}{'_'+str(month) if month else ''}.csv"
        return Response(
            output.encode('utf-8-sig'),  # BOM for Excel 中文兼容
            mimetype='text/csv',
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except Exception as e:
        return server_error(e, "export_csv")
