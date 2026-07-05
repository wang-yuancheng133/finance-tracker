// ═══════════════════════════════════════════════════════════════
// Finance Tracker 类型定义
// ═══════════════════════════════════════════════════════════════

// ── 账户 ──
export interface FinanceAccount {
  id: number;
  name: string;
  source_type: "wechat" | "alipay" | "bank";
  asset_type: string;
  account_number: string;
  balance: number;
  is_active: boolean;
  sort_order: number;
}

// ── 分类 ──
export interface FinanceCategory {
  id: number;
  parent_id: number;
  name: string;
  type: number; // 1=支出 2=收入
  keywords: string;
  icon: string;
  color: string;
  sort_order: number;
}

// ── 交易 ──
export interface Transaction {
  id: number;
  account_id: number | null;
  category_id: number | null;
  type: number;
  amount: number; // 分
  trade_date: string;
  trade_time: string;
  counterparty: string;
  description: string;
  remark: string;
  source_type: string;
  is_duplicate: boolean;
  duplicate_of: number;
  categorized_by: string;
  category_name?: string;
  category_color?: string;
  account_name?: string;
  tag_ids?: number[];
}

// ── 预算 ──
export interface Budget {
  id: number;
  category_id: number;
  year: number;
  month: number;
  amount: number;
  alert_pct: number;
  category_name?: string;
  category_color?: string;
  spent?: number;
  remaining?: number;
  pct_used?: number;
}

// ── 导入 ──
export interface ImportPreviewRow {
  index: number;
  date: string;
  time: string;
  amount: number;
  amount_yuan: number;
  type: number;
  counterparty: string;
  description: string;
  source_type: string;
  category: string;
  is_duplicate: boolean;
}

export interface ImportParseResult {
  batch_id: string;
  detected: string;
  total_rows: number;
  preview_rows: ImportPreviewRow[];
  categorized_count: number;
  duplicate_count: number;
  headers: string[];
}

export interface ImportLog {
  id: number;
  batch_id: string;
  file_name: string;
  source_type: string;
  total_rows: number;
  imported_rows: number;
  skipped_rows: number;
  duplicate_rows: number;
  errors: string[];
  created_at: string;
}

// ── 分析 ──
export interface FinanceSummary {
  month_expense: number;
  month_income: number;
  balance: number;
  mom_change: number;
  avg_daily_expense: number;
  top_category: { name: string; amount: number; pct: number };
  year: number;
  month: number;
}

export interface MonthlyItem {
  period: string;
  expense: number;
  income: number;
}

export interface CategoryItem {
  category_id: number;
  category_name: string;
  category_color: string;
  amount: number;
  pct: number;
}

export interface PredictionPoint {
  ds: string;
  yhat: number;
  yhat_lower: number;
  yhat_upper: number;
}

export interface PredictionData {
  predictions: PredictionPoint[];
  trend: "up" | "down" | "flat";
  generated_at?: string;
  stale?: boolean;
  hint?: string;
}

// ── 同比 ──
export interface YoYCategory {
  category_id: number;
  category_name: string;
  category_color: string;
  cur_amount: number;
  prev_amount: number;
  change_pct: number;
}

export interface YoYData {
  year: number;
  month: number;
  prev_year: number;
  cur_expense: number;
  cur_income: number;
  prev_expense: number;
  prev_income: number;
  expense_yoy: number;
  income_yoy: number;
  categories: YoYCategory[];
}

// ── 分页 ──
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  per_page: number;
}

export interface TransactionListResponse extends PaginatedResponse<Transaction> {
  total_expense: number;
  total_income: number;
}

// ── 定时收支 ──
export interface RecurringItem {
  id: number;
  category_id: number | null;
  account_id: number | null;
  type: number;
  amount: number;
  name: string;
  frequency: string;
  day_of_month: number;
  next_date: string;
  is_active: boolean;
  category_name?: string;
  category_color?: string;
  account_name?: string;
}

// ── 账户余额 ──
export interface AccountBalances {
  accounts: { id: number; name: string; source_type: string; asset_type: string; balance: number }[];
  liquid: number;
  fixed: number;
  investment: number;
  liability: number;
  total_assets: number;
  net_worth: number;
}

// ── API 信封 ──
export interface ApiResponse<T> {
  ok: boolean;
  data?: T;
  error?: string;
}
