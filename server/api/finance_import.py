# -*- coding: utf-8 -*-
"""Finance API — CSV 导入与去重"""

import logging
import io
import csv
import uuid
import hashlib
import re
import json
from flask import Blueprint, request
from db import get_db
from helpers import ok, err, server_error

logger = logging.getLogger(__name__)

finance_import_bp = Blueprint('finance_import', __name__)


# ═══════════════════════════════════════════════════════════════
# 来源自动检测
# ═══════════════════════════════════════════════════════════════

def _find_data_start(all_lines: list[list[str]]) -> tuple[list[str], int]:
    """在所有行中寻找真正的数据表头行，跳过元数据（姓名/账号/导出信息等）

    返回: (headers, data_start_row_index)"""
    for i, line in enumerate(all_lines):
        if len(line) < 3:
            continue
        row_str = ','.join(str(c) for c in line)
        # 支付宝/微信表头特征
        if '交易时间' in row_str and ('交易对方' in row_str or '交易分类' in row_str):
            return line, i + 1
        # 银行表头特征
        if any(kw in row_str for kw in ['交易日期', '记账日期']) and any(kw in row_str for kw in ['摘要', '收入', '支出']):
            return line, i + 1
    # 美团: 找【美团交易账单明细列表】
    for i, line in enumerate(all_lines):
        if '美团交易账单明细列表' in ','.join(str(c) for c in line):
            if i + 1 < len(all_lines):
                return all_lines[i + 1], i + 2
            break

    # fallback: 用第一行
    return all_lines[0] if all_lines else [], 1


def _detect_source(headers: list[str], all_lines: list[list[str]] = None) -> str:
    """根据 CSV 表头自动识别来源类型，扫描所有行匹配特征"""
    for line in (all_lines or []):
        full = ','.join(str(c) for c in line)
        if '京东交易流水' in full or ('京东账号' in full and '交易流水' in full):
            return 'jd'
        if '美团交易账单' in full:
            return 'meituan'
        if '微信支付账单' in full:
            return 'wechat'
        if '支付宝' in full and ('交易记录' in full or '账单' in full or '交易记录明细' in full):
            return 'alipay'

    header_str = ','.join(h.lower() for h in headers)

    if '订单标题' in header_str and '支付方式' in header_str:
        return 'meituan'
    # 京东: 有商户名称+交易说明+收/付款方式（支付宝和微信都没有这些列组合）
    if '商户名称' in header_str and '交易说明' in header_str and '收/付款方式' in header_str:
        return 'jd'
    if '交易分类' in header_str:
        return 'alipay'
    if '交易时间' in header_str and '交易对方' in header_str and '收/支' in header_str:
        if '支付方式' in header_str or '交易单号' in header_str:
            return 'wechat'
        if '交易分类' not in header_str:
            return 'wechat'
    if '微信支付' in header_str:
        return 'wechat'
    if '支付宝' in header_str:
        return 'alipay'
    if any(kw in header_str for kw in ['摘要', '交易日期', '收入', '支出', '余额']):
        return 'bank'

    return 'unknown'


def _parse_amount(val: str) -> float:
    """解析金额字符串，去除 ¥、, 等符号"""
    if not val:
        return 0.0
    val = val.strip().replace('¥', '').replace('￥', '').replace(',', '').replace(' ', '')
    # 处理 负号在后的情况: "35.00-" (银行)
    if val.endswith('-'):
        val = '-' + val[:-1]
    try:
        return float(val)
    except ValueError:
        return 0.0


# ═══════════════════════════════════════════════════════════════
# CSV 解析器
# ═══════════════════════════════════════════════════════════════

def _parse_wechat(csv_reader, headers: list) -> list[dict]:
    """微信支付账单 CSV/Excel — 基于表头自动定位列"""
    # 微信表头常见: 交易时间,交易类型,交易对方,商品,收/支,金额(元),支付方式,当前状态,交易单号,商户单号,备注
    dt_col = cp_col = desc_col = dir_col = amt_col = status_col = -1
    for i, h in enumerate(headers):
        hl = h.strip()
        if '交易时间' in hl and dt_col < 0: dt_col = i
        elif '交易对方' in hl and cp_col < 0: cp_col = i
        elif '商品' in hl and desc_col < 0: desc_col = i
        elif hl == '收/支' and dir_col < 0: dir_col = i
        elif '金额' in hl and amt_col < 0: amt_col = i
        elif '状态' in hl and status_col < 0: status_col = i

    if dt_col < 0: dt_col = 0
    if cp_col < 0: cp_col = 2
    if desc_col < 0: desc_col = 3
    if dir_col < 0: dir_col = 4
    if amt_col < 0: amt_col = 5
    if status_col < 0: status_col = 7

    rows = []
    for line in csv_reader:
        if not line or len(line) < 3:
            continue
        if '交易时间' in str(line[0]) and ('交易对方' in str(line) or '收/支' in str(line)):
            continue

        try:
            trade_time_raw = line[dt_col].strip() if dt_col < len(line) else ''
            direction = line[dir_col].strip() if dir_col < len(line) else ''
            amount_str = line[amt_col].strip() if amt_col < len(line) else '0'
            counterparty = line[cp_col].strip() if cp_col < len(line) else ''
            description = line[desc_col].strip() if desc_col < len(line) else ''
            status = line[status_col].strip() if status_col < len(line) else ''
        except IndexError:
            continue

        if status and '成功' not in status and '入账' not in status:
            continue

        amount = _parse_amount(amount_str)
        if direction == '支出':
            amount = -abs(amount); tx_type = 1
        else:
            amount = abs(amount); tx_type = 2

        date_str = trade_time_raw[:10] if len(trade_time_raw) >= 10 else ''
        time_str = trade_time_raw[11:19] if len(trade_time_raw) >= 19 else '00:00:00'

        if not date_str or amount == 0:
            continue

        rows.append({
            'date': date_str, 'time': time_str,
            'amount': amount, 'amount_yuan': round(abs(amount), 2),
            'type': tx_type, 'counterparty': counterparty,
            'description': description, 'source_type': 'wechat',
            'raw': str(line),
        })
    return rows


def _parse_alipay(csv_reader, headers: list) -> list[dict]:
    """支付宝账单 CSV — 基于表头自动定位列"""
    # 自动定位列（支付宝表头: 交易时间,交易分类,交易对方,商品说明,收/支,金额,...）
    dt_col = cp_col = desc_col = dir_col = amt_col = status_col = -1
    for i, h in enumerate(headers):
        hl = h.strip()
        if '交易时间' in hl and dt_col < 0:
            dt_col = i
        elif '交易对方' in hl and cp_col < 0:
            cp_col = i
        elif '商品' in hl and desc_col < 0:
            desc_col = i
        elif hl == '收/支' and dir_col < 0:
            dir_col = i
        elif '金额' in hl and amt_col < 0:
            amt_col = i
        elif '状态' in hl and status_col < 0:
            status_col = i

    # fallback defaults
    if dt_col < 0: dt_col = 0
    if cp_col < 0: cp_col = 2
    if desc_col < 0: desc_col = 3
    if dir_col < 0: dir_col = 4
    if amt_col < 0: amt_col = 5
    if status_col < 0: status_col = 6

    rows = []
    for line in csv_reader:
        if not line or len(line) < 3:
            continue
        # skip repeated header lines
        if '交易时间' in str(line[0]) and ('交易对方' in str(line) or '交易分类' in str(line)):
            continue

        try:
            trade_time_raw = line[dt_col].strip() if dt_col < len(line) else ''
            counterparty = line[cp_col].strip() if cp_col < len(line) else ''
            description = line[desc_col].strip() if desc_col < len(line) else ''
            direction = line[dir_col].strip() if dir_col < len(line) else ''
            amount_str = line[amt_col].strip() if amt_col < len(line) else '0'
            status = line[status_col].strip() if status_col < len(line) else ''
        except IndexError:
            continue

        if status and '成功' not in status and '不计' not in status:
            continue

        amount = _parse_amount(amount_str)
        if '支' in direction:
            amount = -abs(amount); tx_type = 1
        elif '收' in direction or '不计' in direction:
            amount = abs(amount); tx_type = 2
        else:
            if amount < 0: tx_type = 1
            else: tx_type = 2

        date_str = trade_time_raw[:10] if len(trade_time_raw) >= 10 else ''
        time_str = trade_time_raw[11:19] if len(trade_time_raw) >= 19 else '00:00:00'

        if not date_str or amount == 0:
            continue

        rows.append({
            'date': date_str, 'time': time_str,
            'amount': amount, 'amount_yuan': round(abs(amount), 2),
            'type': tx_type, 'counterparty': counterparty,
            'description': description, 'source_type': 'alipay',
            'raw': str(line),
        })
    return rows


def _parse_meituan(csv_reader, headers: list) -> list[dict]:
    """美团账单 CSV — 自动跳过微信支付的条目"""
    # 表头: 交易创建时间,交易成功时间,交易类型,订单标题,收/支,支付方式,订单金额,实付金额,交易单号,商家单号,备注
    dt_col = cp_col = dir_col = amt_col = pay_col = -1
    for i, h in enumerate(headers):
        hl = h.strip()
        if '交易创建时间' in hl: dt_col = i
        elif '订单标题' in hl: cp_col = i
        elif '收/支' in hl and dir_col < 0: dir_col = i
        elif '实付金额' in hl: amt_col = i
        elif '支付方式' in hl: pay_col = i

    if dt_col < 0: dt_col = 0
    if cp_col < 0: cp_col = 3
    if dir_col < 0: dir_col = 4
    if amt_col < 0: amt_col = 7
    if pay_col < 0: pay_col = 5

    rows = []
    skipped_wx = 0
    for line in csv_reader:
        if not line or len(line) < 5: continue
        if '交易创建时间' in str(line[0]): continue

        try:
            trade_time_raw = line[dt_col].strip() if dt_col < len(line) else ''
            counterparty = line[cp_col].strip() if cp_col < len(line) else ''
            direction = line[dir_col].strip() if dir_col < len(line) else ''
            amount_str = line[amt_col].strip() if amt_col < len(line) else '0'
            pay_method = line[pay_col].strip() if pay_col < len(line) else ''

            # 跳过微信支付（微信账单已覆盖）
            if '微信' in pay_method:
                skipped_wx += 1
                continue

            amount = _parse_amount(amount_str)
            if '支' in direction:
                amount = -abs(amount); tx_type = 1
            else:
                tx_type = 2

            date_str = trade_time_raw[:10] if len(trade_time_raw) >= 10 else ''
            time_str = trade_time_raw[11:19] if len(trade_time_raw) >= 19 else '00:00:00'

            if not date_str or amount == 0: continue

            rows.append({
                'date': date_str, 'time': time_str,
                'amount': amount, 'amount_yuan': round(abs(amount), 2),
                'type': tx_type, 'counterparty': counterparty,
                'description': pay_method, 'source_type': 'meituan',
                'raw': str(line),
            })
        except IndexError:
            continue

    if skipped_wx > 0:
        logger.info("美团导入: 已跳过 %d 条微信支付（避免重复）", skipped_wx)
    return rows


def _parse_jd(csv_reader, headers: list) -> list[dict]:
    """京东账单 CSV — 跳过微信/支付宝支付"""
    # 表头: 交易时间,商户名称,交易说明,金额,收/付款方式,交易状态,收/支,交易分类,交易订单号,商家订单号,备注
    dt_col = cp_col = desc_col = dir_col = amt_col = pay_col = -1
    for i, h in enumerate(headers):
        hl = h.strip()
        if '交易时间' in hl: dt_col = i
        elif '商户名称' in hl: cp_col = i
        elif '交易说明' in hl: desc_col = i
        elif '收/付款方式' in hl: pay_col = i
        elif '收/支' in hl and dir_col < 0: dir_col = i
        elif '金额' in hl: amt_col = i

    if dt_col < 0: dt_col = 0
    if cp_col < 0: cp_col = 1
    if desc_col < 0: desc_col = 2
    if amt_col < 0: amt_col = 3
    if pay_col < 0: pay_col = 4
    if dir_col < 0: dir_col = 6

    rows = []
    skipped = 0
    for line in csv_reader:
        if not line or len(line) < 5: continue
        if '交易时间' in str(line[0]): continue

        try:
            trade_time_raw = line[dt_col].strip() if dt_col < len(line) else ''
            trade_time_raw = line[dt_col].strip() if dt_col < len(line) else ''
            counterparty = line[cp_col].strip() if cp_col < len(line) else ''
            description = line[desc_col].strip() if desc_col < len(line) else ''
            amount_str = line[amt_col].strip() if amt_col < len(line) else '0'
            pay_method = line[pay_col].strip() if pay_col < len(line) else ''
            direction = line[dir_col].strip() if dir_col < len(line) else ''

            # 微信/支付宝支付的跳过（已由微信/支付宝账单覆盖）
            if '微信' in pay_method or '支付宝' in pay_method:
                skipped += 1
                continue

            amount = _parse_amount(amount_str)
            if '支' in direction:
                amount = -abs(amount); tx_type = 1
            else:
                tx_type = 2

            date_str = trade_time_raw[:10] if len(trade_time_raw) >= 10 else ''
            time_str = trade_time_raw[11:19] if len(trade_time_raw) >= 19 else '00:00:00'

            if not date_str or amount == 0: continue

            rows.append({
                'date': date_str, 'time': time_str,
                'amount': amount, 'amount_yuan': round(abs(amount), 2),
                'type': tx_type, 'counterparty': counterparty,
                'description': description, 'source_type': 'jd',
                'raw': str(line),
            })
        except IndexError:
            continue

    if skipped > 0:
        logger.info("京东导入: 已跳过 %d 条微信/支付宝支付", skipped)
    return rows


def _parse_bank(csv_reader, headers: list) -> list[dict]:
    """银行流水 CSV（通用格式：交易日期/摘要/收入/支出/余额）"""
    header_str = ','.join(h.lower() for h in headers)
    rows = []

    # 自动定位列
    date_col = trade_col = income_col = expense_col = desc_col = counter_col = -1
    for i, h in enumerate(headers):
        hl = h.strip().lower()
        if hl in ('交易日期', '记账日期', '交易时间', 'date', '日期'):
            date_col = i
        elif hl in ('摘要', '交易摘要', '交易说明', '用途', 'description', '摘要/附言', '交易附言'):
            desc_col = i
        elif hl in ('收入', '贷方金额', '存入', 'credit', '收入金额'):
            income_col = i
        elif hl in ('支出', '借方金额', '支取', 'debit', '支出金额'):
            expense_col = i
        elif hl in ('交易对方', '对方户名', '对方账户', '商户名称', 'counterparty'):
            counter_col = i

    if date_col < 0:
        date_col = 0
    if desc_col < 0:
        desc_col = 1

    for i, line in enumerate(csv_reader):
        if i == 0 and '交易日期' in str(line):
            continue

        try:
            date_raw = line[date_col].strip() if date_col < len(line) else ''
            if not date_raw:
                continue

            # 标准化日期
            date_str = date_raw[:10].replace('/', '-')
            if not re.match(r'\d{4}-\d{2}-\d{2}', date_str):
                continue

            income = _parse_amount(line[income_col]) if income_col >= 0 and income_col < len(line) else 0
            expense = _parse_amount(line[expense_col]) if expense_col >= 0 and expense_col < len(line) else 0
            desc = line[desc_col].strip() if desc_col < len(line) else ''
            counterparty = line[counter_col].strip() if counter_col >= 0 and counter_col < len(line) else ''

            if income > 0:
                amount = income
                tx_type = 2
            elif expense > 0:
                amount = -expense
                tx_type = 1
            else:
                continue

            rows.append({
                'date': date_str,
                'time': '00:00:00',
                'amount': amount,
                'amount_yuan': round(abs(amount), 2),
                'type': tx_type,
                'counterparty': counterparty or desc,
                'description': desc,
                'source_type': 'bank',
                'raw': str(line),
            })
        except (IndexError, ValueError):
            continue

    return rows


# ═══════════════════════════════════════════════════════════════
# 导入 API
# ═══════════════════════════════════════════════════════════════

@finance_import_bp.route('/api/finance/import/parse', methods=['POST'])
def api_parse_csv():
    """上传 CSV/XLSX → 自动识别来源 → 解析 → 返回预览"""
    f = request.files.get('file')
    if not f:
        return err("请上传文件")

    filename = (f.filename or '').lower()
    content = f.read()

    # ── 处理 Excel (.xlsx) ──
    if filename.endswith('.xlsx'):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True)
            ws = wb.active
            all_lines = [[str(c.value or '') for c in row] for row in ws.iter_rows()]
            wb.close()
        except Exception as e:
            return err(f"Excel 解析失败: {e}")
    else:
        # ── 处理 CSV ──
        try:
            text = content.decode('utf-8-sig')
        except UnicodeDecodeError:
            try:
                text = content.decode('gbk')
            except UnicodeDecodeError:
                return err("无法识别文件编码，请保存为 UTF-8 格式")

        reader = csv.reader(io.StringIO(text))
        all_lines = list(reader)

    if len(all_lines) < 2:
        return err("文件为空或格式不正确")

    # ── 跳过元数据头，找到真正的数据表头 ──
    headers, data_start = _find_data_start(all_lines)

    # ── 来源检测 ──
    source_type = _detect_source(headers, all_lines)

    if source_type == 'unknown':
        return ok({
            "detected": "unknown",
            "headers": list(headers),
            "sample_rows": all_lines[data_start:data_start + 5],
            "hint": "无法自动识别，请确认来源类型",
        })

    # ── 解析数据行 ── 清理 tab/回车
    def _clean(line):
        return [c.strip().replace('\t', '').replace('\r', '') for c in line]
    data_lines = [_clean(l) for l in all_lines[data_start:]]
    headers = _clean(list(headers))

    if source_type == 'wechat':
        rows = _parse_wechat(data_lines, headers)
    elif source_type == 'alipay':
        rows = _parse_alipay(data_lines, headers)
    elif source_type == 'meituan':
        rows = _parse_meituan(data_lines, headers)
    elif source_type == 'jd':
        rows = _parse_jd(data_lines, headers)
    else:
        rows = _parse_bank(data_lines, headers)

    # 关键词分类 + LLM 兜底（不传金额，只传商户名） + 去重检测
    db = get_db()
    cats = db.execute(
        "SELECT id, name, keywords FROM fin_categories WHERE keywords != '' ORDER BY sort_order"
    ).fetchall()
    from finance.categorizer import categorize_rows
    cat_result = categorize_rows(rows, [dict(c) for c in cats])
    logger.info("分类结果: 关键词=%d LLM=%d", cat_result['by_keyword'], cat_result['by_llm'])
    dup_count = _check_duplicates(db, rows)

    total = len(rows)
    preview = rows[:50]

    batch_id = str(uuid.uuid4())
    # 暂存解析结果到 import_logs.errors（JSON），confirm 时读取
    stored_rows = [{
        'index': i,
        'date': r['date'], 'time': r['time'],
        'amount': r['amount'], 'amount_yuan': r['amount_yuan'],
        'type': r['type'],
        'counterparty': r.get('counterparty', ''),
        'description': r.get('description', ''),
        'source_type': r['source_type'],
        'category_id': r.get('_category_id'),
        'category_name': r.get('_category_name', ''),
        'is_duplicate': r.get('_is_duplicate', False),
    } for i, r in enumerate(rows)]
    db.execute(
        """INSERT INTO fin_import_logs (batch_id, file_name, source_type, total_rows, imported_rows, errors)
           VALUES (%s,%s,%s,%s,%s,%s)""",
        (batch_id, filename, source_type, total, 0, json.dumps(stored_rows, ensure_ascii=False))
    )
    db.commit()

    return ok({
        "batch_id": batch_id,
        "detected": source_type,
        "total_rows": total,
        "preview_rows": [{
            "index": i,
            "date": r['date'],
            "time": r['time'],
            "amount": r['amount'],
            "amount_yuan": r['amount_yuan'],
            "type": r['type'],
            "counterparty": r['counterparty'],
            "description": r['description'],
            "source_type": r['source_type'],
            "category": r.get('_category_name', ''),
            "is_duplicate": r.get('_is_duplicate', False),
        } for i, r in enumerate(preview)],
        "categorized_count": sum(1 for r in rows if r.get('_category_id')),
        "duplicate_count": dup_count,
        "headers": list(headers),
    })


@finance_import_bp.route('/api/finance/import/confirm', methods=['POST'])
def api_confirm_import():
    """确认导入：接收前端调整后的数据，写入 fin_transactions"""
    data = request.get_json(silent=True) or {}
    batch_id = data.get('batch_id', '')
    adjustments = data.get('adjustments', {})

    if not batch_id:
        return err("缺少 batch_id")

    db = get_db()
    # 读取暂存的解析结果
    log_row = db.execute(
        "SELECT * FROM fin_import_logs WHERE batch_id=%s", (batch_id,)
    ).fetchone()
    if not log_row:
        return err("导入批次不存在", 404)

    rows = log_row.get('errors', [])
    # JSONB 字段已自动反序列化为 list；如果是字符串则手动解析
    if isinstance(rows, str):
        try:
            rows = json.loads(rows)
        except json.JSONDecodeError:
            return err("解析数据已过期，请重新上传")

    if not rows:
        return err("无数据可导入")

    imported = 0
    skipped = 0
    dup_count = 0

    # 处理去重 + 插入
    for row in rows:
        # 应用前端手动调整的分类
        idx = str(row.get('index', ''))
        if idx in adjustments:
            row['category_id'] = adjustments[idx].get('category_id')
            row['category_name'] = adjustments[idx].get('category_name', '')

        amount = int(float(row['amount']) * 100)
        if amount < 0:
            amount = abs(amount)
            tx_type = 1
        else:
            tx_type = 2

        # 去重检测
        import_hash = hashlib.md5(
            f"{row['source_type']}_{row['date']}_{amount}_{row.get('counterparty','')[:30]}".encode()
        ).hexdigest()

        existing = db.execute(
            "SELECT id FROM fin_transactions WHERE import_hash=%s", (import_hash,)
        ).fetchone()

        if existing:
            dup_count += 1
            skipped += 1
            continue

        # 找到分类 ID
        cat_id = row.get('category_id')
        cat_name = row.get('category_name', '')
        if not cat_id and cat_name:
            cat_row = db.execute(
                "SELECT id FROM fin_categories WHERE name=%s LIMIT 1", (cat_name,)
            ).fetchone()
            if cat_row:
                cat_id = cat_row['id']

        # 找到/创建账户
        acct_name = {'wechat': '微信', 'alipay': '支付宝', 'bank': '银行卡'}.get(row['source_type'], '未知')
        acct_row = db.execute(
            "SELECT id FROM fin_accounts WHERE name=%s", (acct_name,)
        ).fetchone()
        acct_id = acct_row['id'] if acct_row else None

        db.execute(
            """INSERT INTO fin_transactions
               (account_id, category_id, type, amount, trade_date, trade_time,
                counterparty, description, source_type, source_file, import_batch,
                import_hash, categorized_by)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (acct_id, cat_id, tx_type, amount, row['date'], row.get('time', '00:00:00'),
             row.get('counterparty', ''), row.get('description', ''), row['source_type'],
             log_row['file_name'], batch_id, import_hash,
             'keyword' if cat_id else '')
        )
        imported += 1

    db.commit()
    return ok({
        "imported": imported,
        "skipped": skipped,
        "duplicates": dup_count,
        "uncategorized": imported - sum(1 for r in rows if r.get('category_id')),
    })


@finance_import_bp.route('/api/finance/import/logs', methods=['GET'])
def api_import_logs():
    try:
        db = get_db()
        rows = db.execute(
            "SELECT * FROM fin_import_logs ORDER BY created_at DESC LIMIT 20"
        ).fetchall()
        return ok({"logs": [dict(r) for r in rows]})
    except Exception as e:
        return server_error(e, "import_logs")


@finance_import_bp.route('/api/finance/import/dedup-scan', methods=['POST'])
def api_dedup_scan():
    """扫描跨源重复交易"""
    try:
        db = get_db()
        from finance.dedup import scan_duplicates
        result = scan_duplicates(db)
        return ok(result)
    except Exception as e:
        return server_error(e, "dedup_scan")


# ═══════════════════════════════════════════════════════════════
# 内部分类 & 去重辅助
# ═══════════════════════════════════════════════════════════════

def _apply_keyword_categories(db, rows: list[dict]):
    """用关键词匹配给每行打分类标记"""
    cats = db.execute(
        "SELECT id, name, keywords FROM fin_categories WHERE keywords != '' ORDER BY sort_order"
    ).fetchall()

    cat_rules = []
    for c in cats:
        for kw in c['keywords'].split(','):
            kw = kw.strip()
            if kw:
                cat_rules.append((c['id'], c['name'], len(kw), kw))

    cat_rules.sort(key=lambda x: -x[2])  # 长关键词优先

    for row in rows:
        search_text = f"{row['counterparty']} {row['description']}".lower()
        row['_category_id'] = None
        row['_category_name'] = ''
        for cat_id, cat_name, _, kw in cat_rules:
            if kw.lower() in search_text:
                row['_category_id'] = cat_id
                row['_category_name'] = cat_name
                break


def _check_duplicates(db, rows: list[dict]) -> int:
    """检测同一批次内的重复（同日 + 同金额 + 同来源）"""
    dup_count = 0
    seen = set()
    for row in rows:
        key = f"{row['date']}_{row['source_type']}_{abs(row['amount']):.0f}"
        if key in seen:
            row['_is_duplicate'] = True
            dup_count += 1
        else:
            seen.add(key)
            row['_is_duplicate'] = False
    return dup_count
