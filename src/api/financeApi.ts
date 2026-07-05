import { apiGet, apiPost, apiPut, apiDelete } from "./client";
import type {
  FinanceCategory,
  FinanceAccount,
  Transaction,
  Budget,
  ImportParseResult,
  ImportLog,
  FinanceSummary,
  MonthlyItem,
  CategoryItem,
  PredictionData,
  PaginatedResponse,
} from "@/types/finance";

// ── 分类 ──
export function fetchCategories() { return apiGet<{categories: FinanceCategory[]}>("/finance/categories"); }
export function createCategory(d: Record<string,unknown>) { return apiPost<{category: FinanceCategory}>("/finance/categories", d); }
export function updateCategory(id:number,d:Record<string,unknown>) { return apiPut<{category: FinanceCategory}>(`/finance/categories/${id}`, d); }
export function deleteCategory(id:number) { return apiDelete(`/finance/categories/${id}`); }
export function autoCategorize() { return apiPost<{total:number,categorized:number}>("/finance/categories/auto"); }
export function fetchCategoryUsage(id:number) { return apiGet<{transaction_count:number,child_count:number}>(`/finance/categories/${id}/usage`); }

// ── 账户 ──
export function fetchAccounts() { return apiGet<{accounts: FinanceAccount[]}>("/finance/accounts"); }
export function createAccount(d:Record<string,unknown>) { return apiPost<{account: FinanceAccount}>("/finance/accounts", d); }
export function updateAccount(id:number,d:Record<string,unknown>) { return apiPut<{account: FinanceAccount}>(`/finance/accounts/${id}`, d); }
export function deleteAccount(id:number) { return apiDelete(`/finance/accounts/${id}`); }

// ── 交易 ──
export function fetchTransactions(p:Record<string,unknown>) { return apiGet<import("@/types/finance").TransactionListResponse>("/finance/transactions", p); }
export function createTransaction(d:Record<string,unknown>) { return apiPost<{transaction: Transaction}>("/finance/transactions", d); }
export function updateTransaction(id:number,d:Record<string,unknown>) { return apiPut<{transaction: Transaction}>(`/finance/transactions/${id}`, d); }
export function deleteTransaction(id:number) { return apiDelete(`/finance/transactions/${id}`); }
export function batchUpdateTransactions(ids:number[], categoryId:number) { return apiPost("/finance/transactions/batch", {ids, category_id: categoryId}); }
export function batchDeleteTransactions(ids:number[]) { return apiPost("/finance/transactions/batch-delete", {ids}); }
export function batchSetTransactionTags(ids:number[], tagIds:number[], mode?:string) { return apiPost<{affected:number}>("/finance/transactions/batch-tags", {ids, tag_ids: tagIds, mode: mode||'set'}); }

// ── 导入 ──
export function parseCSV(file: File): Promise<ImportParseResult> {
  const fd = new FormData();
  fd.append("file", file);
  return apiPost<ImportParseResult>("/finance/import/parse", fd);
}
export function confirmImport(batchId: string, adjustments: Record<string,unknown>) { return apiPost<{imported:number,skipped:number,duplicates:number,uncategorized:number}>("/finance/import/confirm", {batch_id: batchId, adjustments}); }
export function fetchImportLogs() { return apiGet<{logs: ImportLog[]}>("/finance/import/logs"); }
export function scanDuplicates() { return apiPost<{found:number,marked:number}>("/finance/import/dedup-scan"); }

// ── 分析 ──
export function fetchSummary(year?:number, month?:number) { return apiGet<FinanceSummary>("/finance/analysis/summary", {year, month}); }
export function fetchMonthly() { return apiGet<{monthly: MonthlyItem[]}>("/finance/analysis/monthly"); }
export function fetchByCategory(y?:number,m?:number) { return apiGet<{items:CategoryItem[],total:number}>("/finance/analysis/by-category", {year:y,month:m}); }
export function fetchRecent(limit=10) { return apiGet<{items: Transaction[]}>("/finance/analysis/recent", {limit}); }
export function fetchPrediction() { return apiGet<PredictionData>("/finance/analysis/prediction"); }
export function fetchCategoryDetail(catId:number,year:number,month:number,sortBy?:string,sortDir?:string) { return apiGet<{items:Transaction[]}>("/finance/analysis/category-detail", {category_id:catId,year,month,sort_by:sortBy,sort_dir:sortDir}); }
export function refreshPrediction() { return apiPost<PredictionData>("/finance/analysis/prediction/refresh"); }

// ── 预算 ──
export function fetchBudgets(year:number) { return apiGet<{budgets: Budget[], year: number, cur_month: number}>("/finance/budgets", {year}); }
export function createBudget(d:Record<string,unknown>) { return apiPost<{budget: Budget}>("/finance/budgets", d); }
export function deleteBudget(id:number) { return apiDelete(`/finance/budgets/${id}`); }
export function copyBudgets(fromY:number,toY:number) { return apiPost<{copied:number}>("/finance/budgets/copy", {from_year:fromY,to_year:toY}); }
export function fetchUpcoming() { return apiGet<{items:import('@/types/finance').RecurringItem[]}>("/finance/recurring/upcoming"); }

// ── 定时收支 ──
import type { RecurringItem } from "@/types/finance";
export function fetchRecurring() { return apiGet<{items:RecurringItem[]}>("/finance/recurring"); }
export function createRecurring(d:Record<string,unknown>) { return apiPost<{item:RecurringItem}>("/finance/recurring", d); }
export function updateRecurring(id:number,d:Record<string,unknown>) { return apiPut<{item:RecurringItem}>(`/finance/recurring/${id}`, d); }
export function deleteRecurring(id:number) { return apiDelete(`/finance/recurring/${id}`); }
export function executeRecurring() { return apiPost<{executed:number}>("/finance/recurring/execute"); }
export function backfillRecurring(id:number,months:number) { return apiPost<{preview:{date:string,amount:number,name:string,type:number}[]}>(`/finance/recurring/${id}/backfill`, {months}); }
export function confirmBackfill(id:number,items:{date:string,amount:number}[]) { return apiPost<{created:number}>(`/finance/recurring/${id}/backfill`, {items}); }

// ── 账户余额 ──
import type { AccountBalances } from "@/types/finance";
export function fetchBalances() { return apiGet<AccountBalances>("/finance/accounts/balances"); }

// ── 标签 ──
export function fetchTags() { return apiGet<{tags:{id:number,name:string,color:string}[]}>("/finance/tags"); }
export function createTag(name:string,color?:string) { return apiPost("/finance/tags", {name,color}); }
export function deleteTag(id:number) { return apiDelete(`/finance/tags/${id}`); }
export function setTransactionTags(txId:number,tagIds:number[]) { return apiPost(`/finance/transactions/${txId}/tags`, {tag_ids:tagIds}); }

// ── 快照 & 净值 ──
export function fetchSnapshot() { return apiGet<{items:{period:string,expense:number,income:number,surplus:number}[]}>("/finance/analysis/snapshot"); }
export function fetchNetworth() { return apiGet<{items:{period:string,balance:number}[]}>("/finance/analysis/networth"); }
export function saveNetworth() { return apiPost<{saved:boolean,balance:number}>("/finance/analysis/networth/save"); }
export function fetchMerchants(year?:number,month?:number,limit?:number) { return apiGet<{items:{counterparty:string,total:number,count:number,first:string,last:string}[],year:number|null,month:number|null}>("/finance/analysis/merchants", {year,month,limit}); }
export function fetchMerchantDetail(counterparty:string,year?:number,month?:number) { return apiGet<{items:Transaction[]}>("/finance/analysis/merchant-detail", {counterparty,year,month}); }
export function fetchYoy(year?:number,month?:number) { return apiGet<import("@/types/finance").YoYData>("/finance/analysis/yoy", {year,month}); }
export function exportCsvUrl(p?:Record<string,unknown>) { const q=new URLSearchParams(); for(const[k,v]of Object.entries(p||{}))if(v!=null)q.set(k,String(v)); return `/api/finance/export/csv?${q}`; }
