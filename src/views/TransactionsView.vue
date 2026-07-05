<script setup lang="ts">
import { ref, onMounted, watch, onUnmounted } from "vue";
import { ElMessageBox } from "element-plus";
import { Search, Edit, Delete } from "@element-plus/icons-vue";
import { fetchTransactions, batchUpdateTransactions, batchDeleteTransactions, createTransaction, updateTransaction, deleteTransaction, setTransactionTags, batchSetTransactionTags, fetchTags } from "@/api/financeApi";
import { useFinanceStore } from "@/stores/useFinanceStore";
import { fmtYuan } from "@/utils/format";
import type { Transaction } from "@/types/finance";
import { ElMessage } from "element-plus";

const store = useFinanceStore();
const items = ref<Transaction[]>([]);
const total = ref(0);
const page = ref(1);
const perPage = 50;
const loading = ref(false);
const selectedIds = ref<number[]>([]);

// 手动录入
const manualDialog = ref(false);
const manualForm = ref({ trade_date: new Date().toISOString().slice(0,10), type: 1, amount: "", category_id: null as number|null, account_id: null as number|null, counterparty: "", description: "" });
const manualSaving = ref(false);
async function saveManual() {
  if (!manualForm.value.amount || !manualForm.value.trade_date) { ElMessage.warning("日期和金额必填"); return; }
  manualSaving.value = true;
  try {
    await createTransaction({ ...manualForm.value, amount: parseFloat(manualForm.value.amount) });
    ElMessage.success("已录入"); manualDialog.value = false; load();
    manualForm.value = { trade_date: new Date().toISOString().slice(0,10), type: 1, amount: "", category_id: null, account_id: null, counterparty: "", description: "" };
  } catch (e: unknown) { ElMessage.warning((e as Error).message); }
  finally { manualSaving.value = false; }
}

// 编辑单条
const editDialog = ref(false);
const editingTx = ref<Transaction | null>(null);
const editForm = ref({ trade_date: "", type: 1, amount: "", category_id: null as number|null, account_id: null as number|null, counterparty: "", description: "", remark: "" });
const editSaving = ref(false);
const editTags = ref<number[]>([]);
function openEditDialog(tx: Transaction) {
  editingTx.value = tx;
  editForm.value = {
    trade_date: tx.trade_date, type: tx.type,
    amount: String(tx.amount / 100), category_id: tx.category_id,
    account_id: tx.account_id, counterparty: tx.counterparty,
    description: tx.description, remark: tx.remark || "",
  };
  editTags.value = tx.tag_ids ? [...tx.tag_ids] : [];
  editDialog.value = true;
}
async function saveEdit() {
  if (!editingTx.value) return;
  editSaving.value = true;
  try {
    await updateTransaction(editingTx.value.id, { ...editForm.value, amount: parseFloat(editForm.value.amount) });
    if (editTags.value.length || editingTx.value.tag_ids?.length) {
      await setTransactionTags(editingTx.value.id, editTags.value);
    }
    ElMessage.success("已更新"); editDialog.value = false; load();
  } catch (e: unknown) { ElMessage.warning((e as Error).message); }
  finally { editSaving.value = false; }
}
async function delOne(id: number) {
  try { await ElMessageBox.confirm("删除？","确认",{type:"warning"}); await deleteTransaction(id); load(); } catch {}
}

const keyword = ref("");
const dateRange = ref<[string, string] | null>(null);
const filterCategory = ref<number | null>(null);
const filterAccount = ref<number | null>(null);
const filterType = ref<number | null>(null);
const onlyUncategorized = ref(false);
const onlyDuplicates = ref(false);
const batchCatId = ref<number | null>(null);
const batchTagMode = ref("set");
const batchTagId = ref<number | null>(null);

// 标签
const allTags = ref<{id:number,name:string,color:string}[]>([]);
const filterTagId = ref<number | null>(null);
const totalExpense = ref(0);
const totalIncome = ref(0);

function handleSelect(rows: Transaction[]) { selectedIds.value = rows.map((r) => r.id); }

async function applyBatchCategory() {
  if (!batchCatId.value || selectedIds.value.length === 0) return;
  await batchUpdateTransactions(selectedIds.value, batchCatId.value);
  selectedIds.value = []; load();
}

async function applyBatchTag() {
  if (!batchTagId.value || selectedIds.value.length === 0) return;
  await batchSetTransactionTags(selectedIds.value, [batchTagId.value], batchTagMode.value);
  ElMessage.success("已更新标签"); selectedIds.value = []; load();
}

async function batchDelete() {
  if (selectedIds.value.length === 0) return;
  try {
    await ElMessageBox.confirm(`确认删除 ${selectedIds.value.length} 条交易？`, "确认", { type: "warning" });
    await batchDeleteTransactions(selectedIds.value);
    selectedIds.value = []; load();
  } catch { /* cancel */ }
}

// 搜索防抖 + 请求取消
let debounceTimer: ReturnType<typeof setTimeout> | undefined;
let abortCtrl: AbortController | undefined;
function debouncedLoad() {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(load, 300);
}
async function load() {
  abortCtrl?.abort();
  abortCtrl = new AbortController();
  loading.value = true;
  try {
    const p: Record<string, unknown> = { page: page.value, per_page: perPage };
    if (keyword.value) p.keyword = keyword.value;
    if (dateRange.value) { p.start_date = dateRange.value[0]; p.end_date = dateRange.value[1]; }
    if (filterCategory.value) p.category_id = filterCategory.value;
    if (filterAccount.value) p.account_id = filterAccount.value;
    if (filterType.value) p.type = filterType.value;
    if (onlyUncategorized.value) p.uncategorized = "1";
    if (onlyDuplicates.value) p.duplicates = "1";
    if (filterTagId.value) p.tag_id = filterTagId.value;
    const r = await fetchTransactions(p);
    items.value = r.items; total.value = r.total;
    totalExpense.value = r.total_expense;
    totalIncome.value = r.total_income;
  } catch (e: unknown) { /* ignore aborted */ }
  finally { loading.value = false; }
}

onMounted(async () => { await store.load(); load(); try { allTags.value = (await fetchTags()).tags; } catch {} });
onUnmounted(() => { clearTimeout(debounceTimer); abortCtrl?.abort(); });

// keyword 单独防抖，标签切换即时响应
watch(keyword, () => { page.value = 1; debouncedLoad(); });
watch([onlyUncategorized, onlyDuplicates], () => { page.value = 1; load(); });
watch([filterCategory, filterAccount, filterType, filterTagId, dateRange], () => { page.value = 1; load(); });
watch(page, () => load());
</script>

<template>
  <div class="page-container wide">
    <div class="page-header">
      <h2 class="page-title">交易流水</h2>
      <el-button type="primary" size="small" @click="manualDialog = true">+ 手动录入</el-button>
    </div>

    <div class="quick-filters">
      <span v-for="t in [{v:null,l:'全部'},{v:1,l:'支出'},{v:2,l:'收入'}]" :key="String(t.v)"
        class="qf-tag" :class="{ active: filterType === t.v }" @click="filterType = t.v">{{ t.l }}</span>
      <span class="qf-tag" :class="{ active: onlyUncategorized }" @click="onlyUncategorized = !onlyUncategorized">未分类</span>
      <span class="qf-tag" :class="{ active: onlyDuplicates }" @click="onlyDuplicates = !onlyDuplicates">疑似重复</span>
    </div>

    <div class="filter-bar">
      <el-input v-model="keyword" placeholder="搜索商户/描述..." :prefix-icon="Search" clearable style="width:220px" size="small" />
      <el-date-picker v-model="dateRange" type="daterange" range-separator="至" start-placeholder="开始" end-placeholder="结束" size="small" style="width:220px" />
      <el-select v-model="filterCategory" placeholder="分类" clearable size="small" style="width:110px">
        <el-option v-for="c in store.expenseCategories" :key="c.id" :label="c.name" :value="c.id" />
      </el-select>
      <el-select v-model="filterAccount" placeholder="账户" clearable size="small" style="width:110px">
        <el-option v-for="a in store.accounts" :key="a.id" :label="a.name" :value="a.id" />
      </el-select>
      <el-select v-model="filterTagId" placeholder="标签" clearable size="small" style="width:100px">
        <el-option v-for="t in allTags" :key="t.id" :label="t.name" :value="t.id" />
      </el-select>
    </div>

    <!-- 筛选汇总 -->
    <div class="filter-summary mono" v-if="total > 0">
      <span>筛选结果 {{ total }} 条</span>
      <span>支出 <b style="color:var(--red)">¥{{ fmtYuan(totalExpense) }}</b></span>
      <span>收入 <b style="color:var(--green)">¥{{ fmtYuan(totalIncome) }}</b></span>
      <span>净额 <b :style="{color: totalIncome-totalExpense >= 0 ? 'var(--green)' : 'var(--red)'}">¥{{ fmtYuan(totalIncome - totalExpense) }}</b></span>
    </div>

    <div class="batch-bar" v-if="selectedIds.length">
      已选 {{ selectedIds.length }} 条
      <el-select v-model="batchCatId" placeholder="改分类" size="small" style="width:110px;margin:0 8px">
        <el-option v-for="c in store.expenseCategories" :key="c.id" :label="c.name" :value="c.id" />
      </el-select>
      <el-button size="small" type="primary" @click="applyBatchCategory">应用</el-button>
      <span style="margin:0 4px;color:var(--border)">|</span>
      <el-select v-model="batchTagMode" size="small" style="width:70px">
        <el-option label="设为" value="set" />
        <el-option label="追加" value="add" />
      </el-select>
      <el-select v-model="batchTagId" placeholder="选标签" size="small" style="width:100px">
        <el-option v-for="t in allTags" :key="t.id" :label="t.name" :value="t.id" />
      </el-select>
      <el-button size="small" type="primary" @click="applyBatchTag">应用</el-button>
      <span style="margin:0 4px;color:var(--border)">|</span>
      <el-button size="small" type="danger" @click="batchDelete">删除</el-button>
    </div>

    <el-table :data="items" v-loading="loading" @selection-change="handleSelect" stripe size="small">
      <el-table-column type="selection" width="36" />
      <el-table-column prop="trade_date" label="日期" width="100" />
      <el-table-column label="分类" width="90">
        <template #default="{row}">
          <span class="cat-dot" :style="{ background: row.category_color || '#c4c6d0' }"></span>
          {{ row.category_name || '--' }}
        </template>
      </el-table-column>
      <el-table-column label="金额" width="110">
        <template #default="{row}">
          <span class="mono" :style="{ color: row.type === 1 ? 'var(--red)' : 'var(--green)' }">
            {{ row.type === 1 ? '-' : '+' }}¥{{ fmtYuan(row.amount) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column prop="counterparty" label="商户" min-width="120" />
      <el-table-column label="描述" min-width="100">
        <template #default="{row}">
          <span :style="{ opacity: row.is_duplicate ? 0.4 : 1 }">{{ row.description }}</span>
        </template>
      </el-table-column>
      <el-table-column label="标签" width="130">
        <template #default="{row}">
          <span v-if="row.tag_ids && row.tag_ids.length" style="display:flex;gap:3px;flex-wrap:wrap">
            <span v-for="tid in row.tag_ids" :key="tid" class="tag-dot" :style="{
              background: (allTags.find(t=>t.id===tid)?.color || '#888') + '20',
              color: allTags.find(t=>t.id===tid)?.color || '#888',
              borderColor: allTags.find(t=>t.id===tid)?.color || '#888'
            }">{{ allTags.find(t=>t.id===tid)?.name || tid }}</span>
          </span>
          <span v-else style="color:var(--text-muted);font-size:11px">--</span>
        </template>
      </el-table-column>
      <el-table-column prop="account_name" label="账户" width="70" />
      <el-table-column label="操作" width="80" fixed="right">
        <template #default="{row}">
          <el-button :icon="Edit" size="small" text @click="openEditDialog(row)" />
          <el-button :icon="Delete" size="small" text @click="delOne(row.id)" />
        </template>
      </el-table-column>
    </el-table>

    <el-pagination v-model:current-page="page" :total="total" :page-size="perPage"
      layout="total, prev, pager, next" size="small"
      style="margin-top:16px;justify-content:flex-end" />

    <!-- 手动录入弹窗 -->
    <el-dialog v-model="manualDialog" title="手动录入" width="420px">
      <el-form label-position="top">
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="日期"><el-date-picker v-model="manualForm.trade_date" type="date" style="width:100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="类型"><el-radio-group v-model="manualForm.type"><el-radio-button :value="1">支出</el-radio-button><el-radio-button :value="2">收入</el-radio-button></el-radio-group></el-form-item></el-col>
        </el-row>
        <el-form-item label="金额（元）"><el-input v-model="manualForm.amount" placeholder="如：35.5" /></el-form-item>
        <el-form-item label="商户/描述"><el-input v-model="manualForm.counterparty" placeholder="如：招商银行" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="manualForm.description" /></el-form-item>
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="分类"><el-select v-model="manualForm.category_id" clearable style="width:100%"><el-option v-for="c in [...store.expenseCategories,...store.incomeCategories]" :key="c.id" :label="c.name" :value="c.id" /></el-select></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="账户"><el-select v-model="manualForm.account_id" clearable style="width:100%"><el-option v-for="a in store.accounts" :key="a.id" :label="a.name" :value="a.id" /></el-select></el-form-item></el-col>
        </el-row>
      </el-form>
      <template #footer><el-button @click="manualDialog = false">取消</el-button><el-button type="primary" :loading="manualSaving" @click="saveManual">保存</el-button></template>
    </el-dialog>

    <!-- 编辑弹窗 -->
    <el-dialog v-model="editDialog" title="编辑交易" width="420px">
      <el-form label-position="top">
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="日期"><el-date-picker v-model="editForm.trade_date" type="date" style="width:100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="类型"><el-radio-group v-model="editForm.type"><el-radio-button :value="1">支出</el-radio-button><el-radio-button :value="2">收入</el-radio-button></el-radio-group></el-form-item></el-col>
        </el-row>
        <el-form-item label="金额（元）"><el-input v-model="editForm.amount" /></el-form-item>
        <el-form-item label="商户"><el-input v-model="editForm.counterparty" /></el-form-item>
        <el-form-item label="描述"><el-input v-model="editForm.description" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="editForm.remark" /></el-form-item>
        <el-form-item label="标签">
          <el-select v-model="editTags" multiple placeholder="选择标签" style="width:100%">
            <el-option v-for="t in allTags" :key="t.id" :label="t.name" :value="t.id" />
          </el-select>
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="分类"><el-select v-model="editForm.category_id" clearable style="width:100%"><el-option v-for="c in [...store.expenseCategories,...store.incomeCategories]" :key="c.id" :label="c.name" :value="c.id" /></el-select></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="账户"><el-select v-model="editForm.account_id" clearable style="width:100%"><el-option v-for="a in store.accounts" :key="a.id" :label="a.name" :value="a.id" /></el-select></el-form-item></el-col>
        </el-row>
      </el-form>
      <template #footer><el-button @click="editDialog = false">取消</el-button><el-button type="primary" :loading="editSaving" @click="saveEdit">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<style scoped>

.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-title { font-size: 22px; font-weight: 700; }

.quick-filters { display: flex; gap: 6px; margin-bottom: 12px; }
.qf-tag {
  font-size: 12px; padding: 3px 12px; border-radius: 14px; cursor: pointer;
  background: var(--bg-hover); color: var(--text-secondary);
  border: 1px solid transparent; transition: all 0.15s;
}
.qf-tag:hover { color: var(--text-primary); }
.qf-tag.active { background: var(--accent-light); color: var(--accent); border-color: var(--accent); }

.filter-bar { display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }

.batch-bar {
  display: flex; align-items: center; gap: 4px;
  padding: 8px 16px; margin-bottom: 10px;
  background: var(--accent-light); border: 1px solid var(--accent);
  border-radius: var(--radius-sm); font-size: 13px; color: var(--accent);
}

.cat-dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }

.tag-dot {
  display: inline-block; font-size: 10px; padding: 1px 6px;
  border-radius: 10px; border: 1px solid; white-space: nowrap;
}

.filter-summary {
  display: flex; gap: 20px; padding: 8px 16px; margin-bottom: 10px;
  background: var(--bg-hover); border-radius: var(--radius-sm);
  font-size: 13px; color: var(--text-secondary);
}
</style>
