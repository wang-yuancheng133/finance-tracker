<script setup lang="ts">
import { ref, onMounted } from "vue";
import { ElMessage } from "element-plus";
import { fetchSummary, fetchMonthly, fetchByCategory, fetchRecent, fetchPrediction, fetchBudgets, fetchCategoryDetail, fetchMerchants, fetchMerchantDetail, fetchYoy, refreshPrediction, fetchUpcoming } from "@/api/financeApi";
import { useFinanceStore } from "@/stores/useFinanceStore";
import { fmtYuan } from "@/utils/format";
import type { FinanceSummary, MonthlyItem, CategoryItem, Transaction, PredictionData, Budget, YoYData, RecurringItem } from "@/types/finance";
import SpendingChart from "@/components/finance/SpendingChart.vue";
import CategoryPie from "@/components/finance/CategoryPie.vue";
import PredictionChart from "@/components/finance/PredictionChart.vue";
import MonthNavigator from "@/components/ui/MonthNavigator.vue";

const store = useFinanceStore();
const summary = ref<FinanceSummary | null>(null);
const monthly = ref<MonthlyItem[]>([]);
const categories = ref<CategoryItem[]>([]);
const recentTx = ref<Transaction[]>([]);
const prediction = ref<PredictionData | null>(null);
const budgets = ref<Budget[]>([]);
const merchants = ref<{counterparty:string,total:number,count:number,first:string,last:string}[]>([]);
const merchantDetail = ref<Transaction[]>([]);
const merchantDlg = ref(false);
const merchantDlgName = ref("");
const yoy = ref<YoYData | null>(null);
const upcoming = ref<RecurringItem[]>([]);
const loading = ref(true);
const predictionStale = ref(false);
const generatingPrediction = ref(false);
const lastYear = ref(0);

async function openMerchant(cp: string) {
  merchantDlgName.value = cp; merchantDetail.value = [];
  merchantDlg.value = true;
  try { merchantDetail.value = (await fetchMerchantDetail(cp, dashYear.value, dashMonth.value)).items; } catch {}
}
const dashYear = ref(new Date().getFullYear());
const dashMonth = ref(new Date().getMonth() + 1);

async function loadDashboard() {
  loading.value = true;
  try {
    await store.load();
    const yearChanged = dashYear.value !== lastYear.value;

    const [s, c, r, p, merch, y, up] = await Promise.all([
      fetchSummary(dashYear.value, dashMonth.value),
      fetchByCategory(dashYear.value, dashMonth.value),
      fetchRecent(5),
      fetchPrediction(),
      fetchMerchants(dashYear.value, dashMonth.value, 15),
      fetchYoy(dashYear.value, dashMonth.value),
      fetchUpcoming(),
    ]);
    summary.value = s; categories.value = c.items;
    recentTx.value = r.items;
    prediction.value = p.predictions?.length ? p : null; predictionStale.value = p.stale === true;
    merchants.value = merch.items;
    yoy.value = y;
    upcoming.value = up.items || [];

    if (yearChanged || monthly.value.length === 0) {
      monthly.value = (await fetchMonthly()).monthly;
    }
    if (yearChanged || budgets.value.length === 0) {
      budgets.value = (await fetchBudgets(dashYear.value)).budgets;
    }
    lastYear.value = dashYear.value;
  } catch (e: unknown) {
    ElMessage.warning((e as Error).message || "加载失败");
  } finally { loading.value = false; }
}

async function doGeneratePrediction() {
  generatingPrediction.value = true;
  try {
    const r = await refreshPrediction();
    prediction.value = r.predictions?.length ? r : null;
    predictionStale.value = false;
    ElMessage.success("预测已生成");
  } catch (e: unknown) { ElMessage.warning((e as Error).message || "生成失败"); }
  finally { generatingPrediction.value = false; }
}

onMounted(loadDashboard);

// 分类下钻
const detailDialog = ref(false);
const detailCat = ref<CategoryItem | null>(null);
const detailItems = ref<Transaction[]>([]);
const detailLoading = ref(false);
const detailSortBy = ref("amount");
const detailSortDir = ref("desc");
async function openCategoryDetail(cat: CategoryItem) {
  detailCat.value = cat; detailItems.value = []; detailDialog.value = true; detailLoading.value = true;
  try { detailItems.value = (await fetchCategoryDetail(cat.category_id, dashYear.value, dashMonth.value, detailSortBy.value, detailSortDir.value)).items; }
  catch {} finally { detailLoading.value = false; }
}
async function sortDetail(sortBy: string) {
  if (detailSortBy.value === sortBy) { detailSortDir.value = detailSortDir.value === "desc" ? "asc" : "desc"; }
  else { detailSortBy.value = sortBy; detailSortDir.value = "desc"; }
  if (detailCat.value) {
    detailLoading.value = true;
    try { detailItems.value = (await fetchCategoryDetail(detailCat.value.category_id, dashYear.value, dashMonth.value, detailSortBy.value, detailSortDir.value)).items; }
    catch {} finally { detailLoading.value = false; }
  }
}
</script>

<template>
  <div class="page-container wide" v-loading="loading">
    <div class="page-header">
      <h2 class="page-title">财务概览</h2>
      <MonthNavigator v-model:year="dashYear" v-model:month="dashMonth" @update:year="loadDashboard" @update:month="loadDashboard" />
    </div>

    <!-- Hero: Bento 2/3 + 1/3 环境光晕 -->
    <div class="hero-bento">
      <div class="hb-main">
        <span class="hb-num expense">-¥{{ summary ? fmtYuan(summary.month_expense, 0) : '--' }}</span>
        <span class="hb-label">本月支出</span>
        <span class="hb-meta">
          日均 ¥{{ summary ? fmtYuan(summary.avg_daily_expense, 0) : '--' }}
          <template v-if="yoy">
            <i class="hb-sep"></i>
            同比 <b :class="yoy.expense_yoy>=0?'up':'down'">{{ yoy.expense_yoy >= 0 ? '↑' : '↓' }}{{ Math.abs(yoy.expense_yoy) }}%</b>
          </template>
        </span>
      </div>
      <div class="hb-side">
        <div class="hb-cell">
          <span class="hb-num" :class="summary && summary.balance >= 0 ? 'income' : 'expense'">{{ summary && summary.balance >= 0 ? '+' : '' }}¥{{ summary ? fmtYuan(summary.balance, 0) : '--' }}</span>
          <span class="hb-label">结余</span>
          <span class="hb-meta" v-if="summary">
            较上月 <b :class="summary.mom_change>=0?'up':'down'">{{ summary.mom_change >= 0 ? '↑' : '↓' }}{{ Math.abs(summary.mom_change) }}%</b>
          </span>
        </div>
        <div class="hb-cell">
          <span class="hb-num income">+¥{{ summary ? fmtYuan(summary.month_income, 0) : '--' }}</span>
          <span class="hb-label">收入</span>
          <span class="hb-meta" v-if="yoy">
            同比 <b :class="yoy.income_yoy>=0?'up':'down'">{{ yoy.income_yoy >= 0 ? '↑' : '↓' }}{{ Math.abs(yoy.income_yoy) }}%</b>
          </span>
        </div>
      </div>
    </div>

    <!-- Bento 布局：消费趋势 + 分类占比 -->
    <div class="bento-grid bento-2-1" style="margin-bottom:16px">
      <div class="panel">
        <h3 class="panel-title">月度消费趋势</h3>
        <SpendingChart :data="monthly" style="height:260px" />
      </div>
      <div class="panel">
        <h3 class="panel-title">本月分类支出</h3>
        <div v-if="categories.length===0" class="empty">暂无数据</div>
        <div v-else class="progress-stack">
          <div v-for="c in categories.slice(0,8)" :key="c.category_id" class="progress-row" style="cursor:pointer" @click="openCategoryDetail(c)">
            <span class="progress-label">{{ c.category_name }}</span>
            <div class="progress-bar">
              <div class="progress-fill" :style="{ width: Math.max(c.pct, 2) + '%', background: c.category_color || 'var(--accent)' }"></div>
            </div>
            <span class="progress-amt">¥{{ fmtYuan(c.amount) }} ({{ c.pct }}%)</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 预测 -->
    <div class="panel">
      <div style="display:flex;justify-content:space-between;align-items:center">
        <h3 class="panel-title" style="margin-bottom:0">未来6个月消费预测</h3>
        <el-button v-if="!prediction || predictionStale" size="small" type="primary" :loading="generatingPrediction" @click="doGeneratePrediction">
          {{ predictionStale ? '刷新预测' : '生成预测' }}
        </el-button>
      </div>
      <PredictionChart v-if="prediction && prediction.predictions?.length" :data="prediction" style="height:200px" />
      <div v-else class="empty" style="padding:32px">暂无预测数据，点击"生成预测"基于历史数据推算</div>
    </div>

    <!-- 商户消费排行 -->
    <div class="panel" v-if="merchants.length">
      <h3 class="panel-title">{{ dashMonth }}月消费排行 TOP15</h3>
      <div class="progress-stack">
        <div v-for="mc in merchants.slice(0,15)" :key="mc.counterparty" class="progress-row" style="cursor:pointer" @click="openMerchant(mc.counterparty)">
          <span class="progress-label" style="width:100px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" :title="mc.counterparty">{{ mc.counterparty }}</span>
          <div class="progress-bar">
            <div class="progress-fill" :style="{ width: Math.max(mc.total / (merchants[0]?.total||1) * 100, 1) + '%', background: 'var(--accent)' }"></div>
          </div>
          <span class="progress-amt" style="width:160px">¥{{ fmtYuan(mc.total) }} ({{ mc.count }}笔)</span>
        </div>
      </div>
    </div>

    <!-- 同比变化 -->
    <div class="panel" v-if="yoy && yoy.categories.length">
      <h3 class="panel-title">同比变化 (vs {{ yoy.prev_year }}年{{ yoy.month }}月)</h3>
      <div class="progress-stack">
        <div v-for="yc in yoy.categories.filter(c=>Math.abs(c.change_pct)>=10).slice(0,8)" :key="yc.category_id" class="progress-row">
          <span class="progress-label">{{ yc.category_name }}</span>
          <span style="flex:1"></span>
          <span class="mono" style="font-size:12px;color:var(--text-muted);width:80px;text-align:right">¥{{ fmtYuan(yc.prev_amount) }}</span>
          <span style="color:var(--text-muted);margin:0 4px">→</span>
          <span class="mono" style="font-size:12px;width:80px;text-align:right">¥{{ fmtYuan(yc.cur_amount) }}</span>
          <span class="mono" style="font-size:12px;width:56px;text-align:right" :style="{color: yc.change_pct>0?'var(--red)':'var(--green)'}">
            {{ yc.change_pct > 0 ? '+' : '' }}{{ yc.change_pct }}%
          </span>
        </div>
      </div>
    </div>

    <!-- 近期账单提醒 -->
    <div class="panel" v-if="upcoming.length" style="margin-bottom:16px">
      <h3 class="panel-title">近期账单提醒 (7天内)</h3>
      <div style="display:flex;gap:12px;flex-wrap:wrap">
        <div v-for="u in upcoming" :key="u.next_date+u.name" class="upcoming-chip">
          <span style="font-size:11px;color:var(--text-muted)">{{ u.next_date.slice(5) }}</span>
          <span style="font-size:13px;font-weight:500">{{ u.name }}</span>
          <span class="mono" :style="{color: u.type===1?'var(--red)':'var(--green)'}">{{ u.type===1?'-':'+' }}{{ fmtYuan(u.amount) }}</span>
        </div>
      </div>
    </div>

    <!-- Bento：预算 + 最近交易 -->
    <div class="bento-grid bento-1-2">
      <div class="panel">
        <h3 class="panel-title">预算执行</h3>
        <div v-if="budgets.length===0" class="empty">暂无预算</div>
        <div v-else class="progress-stack">
          <div v-for="b in budgets.slice(0,6)" :key="b.id" class="progress-row">
            <span class="progress-label">{{ b.category_name }}</span>
            <div class="progress-bar">
              <div class="progress-fill" :style="{ width: Math.min(b.pct_used ?? 0, 100) + '%',
                background: (b.pct_used ?? 0)>=100 ? 'var(--red)' : (b.pct_used ?? 0)>=80 ? 'var(--yellow)' : 'var(--accent)' }">
              </div>
            </div>
            <span class="progress-amt">{{ fmtYuan(b.spent ?? 0) }}/{{ fmtYuan(b.amount) }}</span>
          </div>
        </div>
      </div>
      <div class="panel">
        <h3 class="panel-title">最近交易</h3>
        <div v-if="recentTx.length===0" class="empty">暂无</div>
        <div v-for="tx in recentTx" :key="tx.id" class="recent-item">
          <span class="tx-date">{{ tx.trade_date.slice(5) }}</span>
          <span class="tx-cp">{{ tx.counterparty || tx.description || '--' }}</span>
          <span class="tx-amt mono" :class="tx.type===1?'expense':'income'">{{ tx.type===1?'-':'+' }}{{ fmtYuan(tx.amount) }}</span>
        </div>
        <router-link to="/transactions" class="view-all">查看全部 →</router-link>
      </div>
    </div>

    <!-- 分类明细弹窗 -->
    <el-dialog v-model="detailDialog" :title="(detailCat?.category_name||'')+' - '+dashYear+'年'+dashMonth+'月'" width="700px">
      <div v-loading="detailLoading">
        <div style="margin-bottom:8px" v-if="detailItems.length">
          <el-button size="small" text @click="sortDetail('amount')">按金额{{ detailSortBy==='amount' ? (detailSortDir==='desc'?'↓':'↑') : '' }}</el-button>
          <el-button size="small" text @click="sortDetail('trade_date')">按日期{{ detailSortBy==='trade_date' ? (detailSortDir==='desc'?'↓':'↑') : '' }}</el-button>
        </div>
        <el-table :data="detailItems" size="small" max-height="400" stripe>
          <el-table-column prop="trade_date" label="日期" width="100" />
          <el-table-column label="金额" width="110">
            <template #default="{row}"><span class="mono" :style="{color:row.type===1?'var(--red)':'var(--green)'}">{{ row.type===1?'-':'+' }}{{ fmtYuan(row.amount) }}</span></template>
          </el-table-column>
          <el-table-column prop="counterparty" label="商户" />
          <el-table-column prop="description" label="描述" />
          <el-table-column prop="account_name" label="账户" width="80" />
        </el-table>
        <div v-if="!detailLoading && detailItems.length===0" style="text-align:center;padding:32px;color:var(--text-muted)">暂无数据</div>
      </div>
    </el-dialog>

    <el-dialog v-model="merchantDlg" :title="merchantDlgName" width="700px">
      <el-table :data="merchantDetail" size="small" max-height="400" stripe>
        <el-table-column prop="trade_date" label="日期" width="100" />
        <el-table-column label="金额" width="110">
          <template #default="{row}"><span class="mono" :style="{color:row.type===1?'var(--red)':'var(--green)'}">{{ row.type===1?'-':'+' }}{{ fmtYuan(row.amount) }}</span></template>
        </el-table-column>
        <el-table-column prop="category_name" label="分类" width="80" />
        <el-table-column prop="description" label="描述" />
      </el-table>
    </el-dialog>
  </div>
</template>

<style scoped>
.recent-item { display: flex; align-items: center; gap: 10px; padding: 10px 0; border-bottom: 1px solid var(--border-light); }
.recent-item:last-child { border-bottom: none; }
.tx-date { font-size: 12px; color: var(--text-muted); width: 45px; }
.tx-cp { flex: 1; font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tx-amt { font-size: 14px; font-weight: 600; }
.tx-amt.expense { color: var(--red); }
.tx-amt.income { color: var(--green); }
.view-all { display: block; text-align: center; margin-top: 12px; font-size: 13px; color: var(--accent); text-decoration: none; }
.upcoming-chip { display: flex; align-items: center; gap: 8px; padding: 6px 12px; background: var(--bg-hover); border-radius: var(--radius-sm); border: 1px solid var(--border-light); }

/* ── Hero Bento ── */
.hero-bento {
  display: grid; grid-template-columns: 2fr 1fr; gap: 16px;
  margin-bottom: 24px;
}
.hb-main, .hb-cell {
  display: flex; flex-direction: column; justify-content: center;
  padding: 28px 32px; gap: 6px;
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: var(--radius); box-shadow: var(--shadow);
}
.hb-side { display: flex; flex-direction: column; gap: 16px; }

/* ── Typography ── */
.hb-num {
  font-family: var(--font-mono); font-size: 40px; font-weight: 700;
  letter-spacing: -2px; line-height: 1;
}
.hb-side .hb-num { font-size: 28px; letter-spacing: -1px; }
.hb-num.expense { color: var(--red); }
.hb-num.income { color: var(--green); }
.hb-label {
  font-size: 11px; color: var(--text-muted); text-transform: uppercase;
  letter-spacing: 3px;
}
.hb-meta {
  font-family: var(--font-mono); font-size: 11px; color: var(--text-muted);
  display: flex; align-items: center; gap: 6px;
}
.hb-meta .up, .hb-meta b.up { color: var(--red); font-weight: 600; }
.hb-meta .down, .hb-meta b.down { color: var(--green); font-weight: 600; }
.hb-sep { display: inline-block; width: 1px; height: 10px; background: var(--border); }
</style>
