<script setup lang="ts">
import { ref, onMounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { EditPen, Delete } from "@element-plus/icons-vue";
import { fetchBudgets, createBudget, copyBudgets, deleteBudget } from "@/api/financeApi";
import { useFinanceStore } from "@/stores/useFinanceStore";
import { fmtYuan } from "@/utils/format";
import type { Budget } from "@/types/finance";
import MonthNavigator from "@/components/ui/MonthNavigator.vue";

const store = useFinanceStore();
const budgets = ref<Budget[]>([]);
const incomeBudgets = ref<Budget[]>([]);
const loading = ref(false);
const year = ref(new Date().getFullYear());
const editing = ref<number | null>(null);
const editAmount = ref("");
const addVisible = ref(false);
const addCatId = ref<number | null>(null);
const addAmt = ref("");
const addSaving = ref(false);
const addType = ref(1);

async function load() {
  loading.value = true;
  try {
    const all = (await fetchBudgets(year.value)).budgets;
    budgets.value = all.filter(b => store.categoryMap[b.category_id]?.type === 1);
    incomeBudgets.value = all.filter(b => store.categoryMap[b.category_id]?.type === 2);
  } catch (e: unknown) { ElMessage.warning((e as Error).message); }
  finally { loading.value = false; }
}

function startEdit(b: Budget) { editing.value = b.id; editAmount.value = String((b.amount / 100).toFixed(0)); }
async function saveEdit(b: Budget) {
  const amt = parseFloat(editAmount.value);
  if (isNaN(amt) || amt <= 0) { ElMessage.warning("请输入有效金额"); return; }
  try {
    await createBudget({ category_id: b.category_id, year: year.value, amount: amt, alert_pct: b.alert_pct });
    editing.value = null; load();
  } catch (e: unknown) { ElMessage.warning((e as Error).message); }
}

async function handleCopy() {
  try { const r = await copyBudgets(year.value-1, year.value); ElMessage.success("已复制 " + r.copied + " 项"); load(); }
  catch (e: unknown) { ElMessage.warning((e as Error).message); }
}

async function delBudget(b: Budget) {
  try {
    await ElMessageBox.confirm(`删除「${b.category_name}」预算？`, "确认", { type: "warning" });
    await deleteBudget(b.id); load();
  } catch { /* cancel */ }
}

async function addBudget() {
  if (!addCatId.value || !addAmt.value) { ElMessage.warning("请选择分类和金额"); return; }
  addSaving.value = true;
  try {
    await createBudget({ category_id: addCatId.value, year: year.value, amount: parseFloat(addAmt.value), alert_pct: 80 });
    ElMessage.success("已添加"); addVisible.value = false; addCatId.value = null; addAmt.value = ""; load();
  } catch (e: unknown) { ElMessage.warning((e as Error).message); }
  finally { addSaving.value = false; }
}

onMounted(async () => { await store.load(); load(); });
</script>

<template>
  <div class="page-container narrow">
    <div class="page-header">
      <h2 class="page-title">预算管理</h2>
      <div style="display:flex;align-items:center;gap:12px">
        <MonthNavigator mode="year" v-model:year="year" @update:year="load" />
        <el-button size="small" @click="handleCopy">复制去年预算</el-button>
      </div>
    </div>

    <div v-loading="loading">

      <!-- 收入预算 -->
      <h3 class="section-title" style="color:var(--green)">收入预算</h3>
      <div v-if="incomeBudgets.length === 0" class="empty">暂无收入预算</div>
      <div v-for="b in incomeBudgets" :key="'i'+b.id" class="budget-card income-card">
        <div class="b-header">
          <span class="b-cat">{{ b.category_name }}</span>
          <span style="display:flex;align-items:center;gap:8px">
            <span class="mono">已收 ¥{{ fmtYuan(b.spent ?? 0) }} / 年度 ¥{{ fmtYuan(b.amount) }}</span>
            <el-button :icon="Delete" size="small" text type="danger" @click="delBudget(b)" />
          </span>
        </div>
        <div class="b-progress">
          <div class="b-track"><div class="b-fill" :style="{ width: Math.min(b.pct_used ?? 0, 100) + '%', background: 'var(--green)' }"></div></div>
          <span class="b-pct mono">{{ b.pct_used }}%</span>
        </div>
      </div>

      <!-- 汇总 -->
      <div class="summary-row mono">
        <span>年度收入预算 <b style="color:var(--green)">¥{{ fmtYuan(incomeBudgets.reduce((s,b)=>s+(b.amount||0),0), 0) }}</b></span>
        <span>年度支出预算 <b style="color:var(--red)">¥{{ fmtYuan(budgets.reduce((s,b)=>s+(b.amount||0),0), 0) }}</b></span>
        <span>预计年结余 <b :style="{color: (incomeBudgets.reduce((s,b)=>s+(b.amount||0),0) - budgets.reduce((s,b)=>s+(b.amount||0),0)) >= 0 ? 'var(--green)' : 'var(--red)'}">¥{{ fmtYuan(incomeBudgets.reduce((s,b)=>s+(b.amount||0),0) - budgets.reduce((s,b)=>s+(b.amount||0),0), 0) }}</b></span>
      </div>

      <!-- 支出预算 -->
      <h3 class="section-title" style="color:var(--red)">支出预算</h3>
      <div v-if="budgets.length === 0" class="empty">暂无支出预算，点击下方添加</div>
      <div v-for="b in budgets" :key="b.id" class="budget-card">
        <div class="b-header">
          <span class="b-cat">{{ b.category_name }}</span>
          <span style="display:flex;align-items:center;gap:8px">
            <span class="b-status" :style="{ color: (b.pct_used ?? 0) >= 100 ? 'var(--red)' : (b.pct_used ?? 0) >= 80 ? 'var(--yellow)' : 'var(--green)' }">
              {{ (b.pct_used ?? 0) >= 100 ? '超支' : (b.pct_used ?? 0) >= 80 ? '预警' : '正常' }}
            </span>
            <el-button :icon="Delete" size="small" text type="danger" @click="delBudget(b)" />
          </span>
        </div>
        <div class="b-progress">
          <div class="b-track">
            <div class="b-fill" :style="{
              width: Math.min(b.pct_used ?? 0, 100) + '%',
              background: (b.pct_used ?? 0) >= 100 ? 'var(--red)' : (b.pct_used ?? 0) >= 80 ? 'var(--yellow)' : 'var(--accent)'
            }"></div>
          </div>
          <span class="b-pct mono">{{ b.pct_used }}%</span>
        </div>
        <div class="b-bottom">
          <span class="b-spent mono">已用 <b>¥{{ fmtYuan(b.spent ?? 0) }}</b> / 年度 ¥{{ fmtYuan(b.amount) }}</span>
          <span v-if="editing === b.id" class="b-edit-row">
            <el-input v-model="editAmount" size="small" style="width:90px" @keyup.enter="saveEdit(b)" />
            <el-button size="small" type="primary" @click="saveEdit(b)">保存</el-button>
          </span>
          <span v-else class="b-budget">
            / 预算 <span class="b-edit-link" @click="startEdit(b)">¥{{ fmtYuan(b.amount) }} <el-icon :size="12"><EditPen /></el-icon></span>
          </span>
          <span class="b-remain mono">剩 ¥{{ fmtYuan(b.remaining ?? 0) }}</span>
        </div>
      </div>
    </div>

    <el-button style="margin-top:16px" @click="addVisible = true">+ 添加预算</el-button>

    <el-dialog v-model="addVisible" title="添加预算" width="320px">
      <el-radio-group v-model="addType" style="margin-bottom:12px">
        <el-radio-button :value="1">支出</el-radio-button>
        <el-radio-button :value="2">收入</el-radio-button>
      </el-radio-group>
      <el-select v-model="addCatId" placeholder="选择分类" style="width:100%;margin-bottom:12px">
        <el-option v-for="c in (addType === 1 ? store.expenseCategories : store.incomeCategories)" :key="c.id" :label="c.name" :value="c.id" />
      </el-select>
      <el-input v-model="addAmt" placeholder="预算金额（元）" />
      <template #footer>
        <el-button @click="addVisible = false">取消</el-button>
        <el-button type="primary" :loading="addSaving" @click="addBudget">添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>

.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.page-title { font-size: 22px; font-weight: 700; }
.month-picker { display: flex; align-items: center; gap: 6px; }
.month-label { font-size: 15px; font-weight: 600; font-family: var(--font-mono); min-width: 100px; text-align: center; }

.empty { text-align: center; padding: 48px; color: var(--text-muted); font-size: 14px; }

.budget-card {
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 18px 24px; margin-bottom: 12px; box-shadow: var(--shadow);
}
.b-header { display: flex; justify-content: space-between; margin-bottom: 10px; }
.b-cat { font-size: 15px; font-weight: 600; }
.b-status { font-size: 12px; }
.b-progress { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; }
.b-track { flex: 1; height: 8px; background: var(--border-light); border-radius: 4px; overflow: hidden; }
.b-fill { height: 100%; border-radius: 4px; transition: width 0.3s; }
.b-pct { font-size: 12px; color: var(--text-muted); width: 36px; text-align: right; }

.b-bottom { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-secondary); }
.b-spent b { color: var(--text-primary); }
.b-budget { color: var(--text-secondary); }
.b-edit-link { color: var(--accent); cursor: pointer; border-bottom: 1px dashed var(--accent); }
.b-remain { color: var(--text-muted); margin-left: auto; }
.b-edit-row { display: flex; gap: 6px; }
</style>
