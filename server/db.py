# -*- coding: utf-8 -*-
"""PostgreSQL 连接管理与表初始化"""

import psycopg2
import psycopg2.extras
import logging
import threading
from config import PG_HOST, PG_PORT, PG_DATABASE, PG_USER, PG_PASSWORD

logger = logging.getLogger(__name__)

_conn = None
_conn_lock = threading.Lock()
_tables_ok = False


class _DBCursor:
    """psycopg2 连接兼容包装器"""

    def __init__(self, conn):
        self._conn = conn
        self._cur = conn.cursor()

    def execute(self, sql, params=None):
        try:
            if params is None:
                self._cur.execute(sql)
            else:
                self._cur.execute(sql, params)
        except psycopg2.errors.InFailedSqlTransaction:
            logger.debug("DBCursor auto-recovery: rolling back and retrying")
            self._conn.rollback()
            if params is None:
                self._cur.execute(sql)
            else:
                self._cur.execute(sql, params)
        return self._cur

    def executemany(self, sql, params):
        psycopg2.extras.execute_values(self._cur, sql, params)
        return self._cur

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._cur.close()


def get_db():
    global _conn
    if _conn is None or _conn.closed:
        with _conn_lock:
            if _conn is None or _conn.closed:
                _conn = psycopg2.connect(
                    host=PG_HOST, port=PG_PORT,
                    database=PG_DATABASE, user=PG_USER, password=PG_PASSWORD,
                    connect_timeout=10,
                )
                _conn.autocommit = False
                _conn.cursor_factory = psycopg2.extras.RealDictCursor
                if not _tables_ok:
                    init_tables(_conn)
    return _DBCursor(_conn)


def init_tables(conn):
    """初始化所有业务表 + 索引 + 预设分类"""
    global _tables_ok
    cur = conn.cursor()

    try:
        # ─── fin_categories ──────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_categories (
                id SERIAL PRIMARY KEY,
                parent_id INTEGER DEFAULT 0,
                name TEXT NOT NULL,
                type SMALLINT NOT NULL DEFAULT 1,
                keywords TEXT DEFAULT '',
                icon TEXT DEFAULT '',
                color TEXT DEFAULT '#00d4ff',
                sort_order INTEGER DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)

        # ─── fin_accounts ────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_accounts (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                source_type TEXT NOT NULL DEFAULT 'bank',
                asset_type TEXT NOT NULL DEFAULT 'liquid',
                account_number TEXT DEFAULT '',
                balance BIGINT DEFAULT 0,
                is_active BOOLEAN DEFAULT TRUE,
                sort_order INTEGER DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)

        # ─── fin_transactions ─────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_transactions (
                id BIGSERIAL PRIMARY KEY,
                account_id INTEGER REFERENCES fin_accounts(id) ON DELETE SET NULL,
                category_id INTEGER REFERENCES fin_categories(id) ON DELETE SET NULL,
                type SMALLINT NOT NULL DEFAULT 1,
                amount BIGINT NOT NULL,
                trade_date DATE NOT NULL,
                trade_time TIME DEFAULT '00:00:00',
                counterparty TEXT DEFAULT '',
                description TEXT DEFAULT '',
                remark TEXT DEFAULT '',
                source_type TEXT DEFAULT 'manual',
                source_file TEXT DEFAULT '',
                source_row INTEGER DEFAULT 0,
                import_batch TEXT DEFAULT '',
                import_hash TEXT DEFAULT '',
                is_duplicate BOOLEAN DEFAULT FALSE,
                duplicate_of BIGINT DEFAULT 0,
                categorized_by TEXT DEFAULT '',
                created_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)

        # ─── fin_budgets ──────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_budgets (
                id SERIAL PRIMARY KEY,
                category_id INTEGER REFERENCES fin_categories(id) ON DELETE CASCADE,
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                amount BIGINT NOT NULL DEFAULT 0,
                alert_pct INTEGER DEFAULT 80,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                UNIQUE(category_id, year, month)
            )
        """)

        # ─── fin_import_logs ──────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_import_logs (
                id SERIAL PRIMARY KEY,
                batch_id TEXT NOT NULL UNIQUE,
                file_name TEXT DEFAULT '',
                source_type TEXT DEFAULT '',
                total_rows INTEGER DEFAULT 0,
                imported_rows INTEGER DEFAULT 0,
                skipped_rows INTEGER DEFAULT 0,
                duplicate_rows INTEGER DEFAULT 0,
                errors JSONB DEFAULT '[]',
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)

        # ─── fin_tags / fin_transaction_tags ─────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_tags (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                color TEXT DEFAULT '#00d4ff',
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_transaction_tags (
                transaction_id BIGINT REFERENCES fin_transactions(id) ON DELETE CASCADE,
                tag_id INTEGER REFERENCES fin_tags(id) ON DELETE CASCADE,
                PRIMARY KEY (transaction_id, tag_id)
            )
        """)
        # ─── fin_balance_snapshots ────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_balance_snapshots (
                id SERIAL PRIMARY KEY,
                year INTEGER NOT NULL,
                month INTEGER NOT NULL,
                total_assets BIGINT DEFAULT 0,
                total_liabilities BIGINT DEFAULT 0,
                total_balance BIGINT DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                UNIQUE(year, month)
            )
        """)

        # ─── fin_recurring ───────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_recurring (
                id SERIAL PRIMARY KEY,
                category_id INTEGER REFERENCES fin_categories(id) ON DELETE SET NULL,
                account_id INTEGER REFERENCES fin_accounts(id) ON DELETE SET NULL,
                type SMALLINT NOT NULL DEFAULT 1,
                amount BIGINT NOT NULL,
                name TEXT NOT NULL DEFAULT '',
                frequency TEXT NOT NULL DEFAULT 'monthly',
                day_of_month INTEGER DEFAULT 1,
                next_date DATE,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)

        # ─── fin_predictions ──────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS fin_predictions (
                id SERIAL PRIMARY KEY,
                prediction_type TEXT NOT NULL DEFAULT 'monthly',
                params_json JSONB DEFAULT '{}',
                result_json JSONB NOT NULL,
                generated_at TIMESTAMPTZ DEFAULT NOW()
            )
        """)

        conn.commit()
        _tables_ok = True
    except Exception as e:
        conn.rollback()
        logger.error("建表失败: %s", e)
        cur.close()
        return

    # ─── 索引 ─────────────────────────────────────────────────
    try:
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fin_tx_date ON fin_transactions (trade_date DESC)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fin_tx_category ON fin_transactions (category_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fin_tx_account ON fin_transactions (account_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fin_tx_hash ON fin_transactions (import_hash)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fin_tx_source ON fin_transactions (source_type)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fin_tx_duplicate ON fin_transactions (is_duplicate)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fin_tx_categorized ON fin_transactions (categorized_by)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_fin_tx_counterparty ON fin_transactions USING gin (counterparty gin_trgm_ops)")
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.warning("索引创建失败: %s", e)

    # ─── pg_trgm 扩展 ─────────────────────────────────────────
    try:
        cur.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        conn.commit()
    except Exception:
        conn.rollback()

    # ─── 预设分类 ─────────────────────────────────────────────
    try:
        cur.execute("SELECT COUNT(*) FROM fin_categories")
        existing_count = cur.fetchone()["count"]
        if existing_count == 0:
            _seed_categories(cur)
            conn.commit()
            logger.info("预设分类已初始化 (%d 条)", len(_get_cat_defs()))
        else:
            # 已有分类 → 仅更新关键词（保留 ID 不变）
            _update_category_keywords(cur)
            conn.commit()
            logger.info("分类关键词已更新 (%d 条)", existing_count)
    except Exception as e:
        conn.rollback()
        logger.warning("预设分类初始化失败: %s", e)

    cur.close()


def _get_cat_defs():
    """返回预设分类定义（不写DB）"""
    from finance.keywords_data import KEYWORD_MAP, INCOME_KEYWORD_MAP
    return [
        (1, '餐饮',   KEYWORD_MAP['餐饮'],   '#ef5350', 1),
        (1, '交通',   KEYWORD_MAP['交通'],   '#ff9800', 2),
        (1, '购物',   KEYWORD_MAP['购物'],   '#e91e63', 3),
        (1, '居住',   KEYWORD_MAP['居住'],   '#795548', 4),
        (1, '娱乐',   KEYWORD_MAP['娱乐'],   '#9c27b0', 5),
        (1, '医疗',   KEYWORD_MAP['医疗'],   '#f44336', 6),
        (1, '教育',   KEYWORD_MAP['教育'],   '#2196f3', 7),
        (1, '人情',   KEYWORD_MAP['人情'],   '#00bcd4', 8),
        (1, '金融',   KEYWORD_MAP['金融'],   '#607d8b', 9),
        (1, '通讯',   KEYWORD_MAP['通讯'],   '#546e7a', 10),
        (1, '其他',   KEYWORD_MAP['其他'],   '#9e9e9e', 11),
        (2, '工资',   INCOME_KEYWORD_MAP['工资'],   '#4caf50', 12),
        (2, '投资收益', INCOME_KEYWORD_MAP['投资收益'], '#ff9800', 13),
        (2, '退款',   INCOME_KEYWORD_MAP['退款'],   '#2196f3', 14),
        (2, '兼职',   INCOME_KEYWORD_MAP['兼职'],   '#00bcd4', 15),
        (2, '其他收入', INCOME_KEYWORD_MAP['其他收入'], '#9e9e9e', 16),
    ]


def _seed_categories(cur):
    """预设分类 — 仅首次初始化时调用"""
    cat_defs = _get_cat_defs()
    cats = []
    for cat_type, name, kws, color, order in cat_defs:
        keyword_str = ','.join(kws)
        cats.append((cat_type, name, keyword_str, color, order))
    psycopg2.extras.execute_values(
        cur,
        "INSERT INTO fin_categories (type, parent_id, name, keywords, icon, color, sort_order) "
        "VALUES %s",
        [(t, 0, n, k, '', c, s) for t, n, k, c, s in cats],
    )


def _update_category_keywords(cur):
    """更新已有分类的关键词——按名称匹配，保留 ID"""
    from finance.keywords_data import KEYWORD_MAP, INCOME_KEYWORD_MAP
    kw_map = {**KEYWORD_MAP, **INCOME_KEYWORD_MAP}
    for name, kws in kw_map.items():
        keyword_str = ','.join(kws)
        cur.execute(
            "UPDATE fin_categories SET keywords=%s WHERE name=%s",
            (keyword_str, name)
        )
