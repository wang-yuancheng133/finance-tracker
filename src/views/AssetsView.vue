<script setup lang="ts">
import { ref, onMounted, computed } from "vue";
import { ElMessage } from "element-plus";
import { Plus, Edit, Delete } from "@element-plus/icons-vue";
import { WalletOutlined, HomeOutlined, RiseOutlined, WarningOutlined } from "@ant-design/icons-vue";
import { fetchAccounts, updateAccount, createAccount, deleteAccount, fetchUpcoming, fetchNetworth, saveNetworth, fetchBalances } from "@/api/financeApi";
import { fmtYuan } from "@/utils/format";
import { useFinanceStore } from "@/stores/useFinanceStore";
import type { FinanceAccount, RecurringItem, AccountBalances } from "@/types/finance";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
use([LineChart, GridComponent, TooltipComponent, CanvasRenderer]);

const store = useFinanceStore();
const accounts = ref<FinanceAccount[]>([]);
const upcoming = ref<RecurringItem[]>([]);
const networth = ref<{period:string,total_assets:number,total_liabilities:number,net_worth:number}[]>([]);
const savingSnap = ref(false);
const acctDialog = ref(false);
const editingAcct = ref<FinanceAccount | null>(null);
const acctForm = ref({ name: "", source_type: "bank", asset_type: "liquid", balance: "" });
const balances = ref<AccountBalances | null>(null);

const assetLabels: Record<string,string> = { liquid: "流动资产", fixed: "固定资产", investment: "投资资产", liability: "负债" };
const assetTypeOptions = [
  { value: "liquid", label: "流动资产 (现金/存款/微信/支付宝)" },
  { value: "fixed", label: "固定资产 (房产/车)" },
  { value: "investment", label: "投资资产 (股票/基金)" },
  { value: "liability", label: "负债 (房贷/车贷/信用卡)" },
];
const sourceTypeOptions = [
  { value: "wechat", label: "微信" },
  { value: "alipay", label: "支付宝" },
  { value: "bank", label: "银行卡" },
];

const assetAccounts = computed(() => accounts.value.filter(a => a.asset_type !== "liability"));
const liabilityAccounts = computed(() => accounts.value.filter(a => a.asset_type === "liability"));

async function load() {
  await store.load();
  const [bal, up, nw] = await Promise.all([
    fetchBalances(), fetchUpcoming().catch(()=>({items:[]})),
    fetchNetworth().catch(()=>({items:[]}))
  ]);
  balances.value = bal;
  upcoming.value = up.items;
  networth.value = nw.items as any;
  accounts.value = (await fetchAccounts()).accounts;
}

function openAcctDialog(a?: FinanceAccount) {
  editingAcct.value = a || null;
  acctForm.value = a
    ? { name: a.name, source_type: a.source_type, asset_type: a.asset_type||"liquid", balance: String((a.balance||0)/100) }
    : { name: "", source_type: "bank", asset_type: "liquid", balance: "" };
  acctDialog.value = true;
}
async function saveAcct() {
  if (!acctForm.value.name) { ElMessage.warning("请输入名称"); return; }
  const d = { ...acctForm.value, asset_type: acctForm.value.asset_type, balance: parseFloat(acctForm.value.balance||"0") };
  editingAcct.value ? await updateAccount(editingAcct.value.id, d) : await createAccount(d);
  acctDialog.value = false; load();
}
async function delAcct(id: number) {
  try {
    const { ElMessageBox } = await import("element-plus");
    await ElMessageBox.confirm("删除账户？"); await deleteAccount(id); load();
  } catch {}
}

async function handleSaveSnapshot() {
  savingSnap.value = true;
  try { await saveNetworth(); ElMessage.success("快照已保存"); load(); }
  catch { ElMessage.warning("保存失败"); }
  finally { savingSnap.value = false; }
}

const networthOption = computed(() => ({
  tooltip: { trigger: "axis" as const },
  grid: { left: 60, right: 16, top: 8, bottom: 28 },
  xAxis: { type: "category" as const, data: networth.value.map(d=>d.period.slice(2)), axisLabel:{color:"#8e90a6",fontSize:11} },
  yAxis: { type: "value" as const, axisLabel:{color:"#8e90a6",fontSize:11,formatter:(v:number)=>(v/10000).toFixed(1)+"w"}, splitLine:{lineStyle:{color:"#f0f1f5"}} },
  series: [
    { name:"总资产", type:"line", data:networth.value.map(d=>d.total_assets/100), smooth:true, lineStyle:{color:"#3366ff",width:2.5}, areaStyle:{color:{type:"linear",x:0,y:0,x2:0,y2:1,colorStops:[{offset:0,color:"rgba(51,102,255,0.12)"},{offset:1,color:"rgba(51,102,255,0.01)"}]}}, itemStyle:{color:"#3366ff"} },
    { name:"净资产", type:"line", data:networth.value.map(d=>d.net_worth/100), smooth:true, lineStyle:{color:"#00b578",width:2.5}, itemStyle:{color:"#00b578"} },
    { name:"总负债", type:"line", data:networth.value.map(d=>d.total_liabilities/100), smooth:true, lineStyle:{color:"#ff4d4f",width:2,type:"dashed"}, itemStyle:{color:"#ff4d4f"} },
  ],
}));

onMounted(load);
</script>

<template>
  <div class="page-container wide">
    <h2 class="page-title">资产负债</h2>

    <!-- Hero + 子卡片 -->
    <div v-if="balances">
      <div class="hero-card" style="margin-bottom:16px">
        <div class="hero-label">净资产</div>
        <div class="hero-value mono">¥{{ fmtYuan(balances.net_worth, 0) }}</div>
        <div class="hero-sub">
          总资产 ¥{{ fmtYuan(balances.total_assets, 0) }} &nbsp;·&nbsp; 总负债 ¥{{ fmtYuan(balances.liability, 0) }}
          <el-button size="small" :loading="savingSnap" @click="handleSaveSnapshot" style="margin-left:16px;vertical-align:middle">保存本月快照</el-button>
        </div>
      </div>
      <div class="bento-grid bento-3" style="margin-bottom:16px">
        <div class="stat-card-sm"><div class="stat-icon"><WalletOutlined :style="{color:'var(--accent)',fontSize:'22px'}" /></div><div class="stat-label">流动资产</div><div class="stat-value mono">¥{{ fmtYuan(balances.liquid, 0) }}</div></div>
        <div class="stat-card-sm"><div class="stat-icon"><HomeOutlined :style="{color:'var(--accent)',fontSize:'22px'}" /></div><div class="stat-label">固定资产</div><div class="stat-value mono">¥{{ fmtYuan(balances.fixed, 0) }}</div></div>
        <div class="stat-card-sm"><div class="stat-icon"><RiseOutlined :style="{color:'var(--accent)',fontSize:'22px'}" /></div><div class="stat-label">投资资产</div><div class="stat-value mono">¥{{ fmtYuan(balances.investment, 0) }}</div></div>
      </div>
      <div class="stat-card-sm danger" style="margin-bottom:16px">
        <div class="stat-label"><WarningOutlined :style="{color:'var(--red)',marginRight:'6px'}" />负债</div>
        <div class="stat-value mono" style="color:var(--red)">¥{{ fmtYuan(balances.liability, 0) }}</div>
      </div>
    </div>

    <!-- 净值曲线 -->
    <div class="panel" style="margin-top:16px">
      <h3 class="panel-title">净值曲线</h3>
      <VChart v-if="networth.length" :option="networthOption" autoresize style="height:180px" />
      <div v-else class="empty">暂无快照，添加账户后点"保存本月快照"开始积累</div>
    </div>

    <!-- 资产表 + 负债表并排 -->
    <div style="display:flex;gap:16px;margin-top:16px">
      <!-- 资产 -->
      <div class="panel" style="flex:1">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
          <h3 class="panel-title" style="margin:0">资产明细</h3>
          <el-button :icon="Plus" size="small" @click="openAcctDialog()">添加</el-button>
        </div>
        <el-table :data="assetAccounts" size="small" stripe>
          <el-table-column prop="name" label="名称" />
          <el-table-column label="类别" width="80">
            <template #default="{row}">{{ assetLabels[row.asset_type||'liquid'] }}</template>
          </el-table-column>
          <el-table-column label="余额" width="120">
            <template #default="{row}"><span class="mono">¥{{ (row.balance/100).toLocaleString() }}</span></template>
          </el-table-column>
          <el-table-column label="操作" width="80">
            <template #default="{row}">
              <el-button :icon="Edit" size="small" text @click="openAcctDialog(row)" />
              <el-button :icon="Delete" size="small" text @click="delAcct(row.id)" />
            </template>
          </el-table-column>
        </el-table>
        <div v-if="assetAccounts.length===0" class="empty" style="padding:16px">暂无资产，点击添加</div>
      </div>

      <!-- 负债 -->
      <div class="panel" style="flex:1">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
          <h3 class="panel-title" style="margin:0;color:var(--red)">负债明细</h3>
          <el-button :icon="Plus" size="small" @click="openAcctDialog()">添加</el-button>
        </div>
        <el-table :data="liabilityAccounts" size="small" stripe>
          <el-table-column prop="name" label="名称" />
          <el-table-column label="余额" width="120">
            <template #default="{row}"><span class="mono" style="color:var(--red)">¥{{ (row.balance/100).toLocaleString() }}</span></template>
          </el-table-column>
          <el-table-column label="操作" width="80">
            <template #default="{row}">
              <el-button :icon="Edit" size="small" text @click="openAcctDialog(row)" />
              <el-button :icon="Delete" size="small" text @click="delAcct(row.id)" />
            </template>
          </el-table-column>
        </el-table>
        <div v-if="liabilityAccounts.length===0" class="empty" style="padding:16px">暂无负债</div>
      </div>
    </div>

    <!-- 账单提醒（始终显示） -->
    <div class="panel" style="margin-top:16px">
      <h3 class="panel-title">7天内账单提醒</h3>
      <el-table v-if="upcoming.length" :data="upcoming" size="small" stripe>
        <el-table-column prop="name" label="事项" />
        <el-table-column label="类型" width="60">
          <template #default="{row}"><el-tag :type="row.type===1?'danger':'success'" size="small">{{ row.type===1?'支出':'收入' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="金额" width="110">
          <template #default="{row}"><span class="mono">¥{{ (row.amount/100).toLocaleString() }}</span></template>
        </el-table-column>
        <el-table-column prop="next_date" label="到期日" width="100" />
      </el-table>
      <div v-else class="empty">暂无即将到期的账单</div>
    </div>

    <!-- 弹窗 -->
    <el-dialog v-model="acctDialog" :title="editingAcct?'编辑账户':'添加账户'" width="400px">
      <el-form label-position="top">
        <el-form-item label="名称"><el-input v-model="acctForm.name" placeholder="如：招商银行储蓄卡 / 房贷" /></el-form-item>
        <el-form-item label="资产类别">
          <el-select v-model="acctForm.asset_type" style="width:100%">
            <el-option v-for="t in assetTypeOptions" :key="t.value" :label="t.label" :value="t.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="来源">
          <el-input v-model="acctForm.source_type" placeholder="如：招商银行/证券账户/现金/房贷银行" />
        </el-form-item>
        <el-form-item label="金额（元）"><el-input v-model="acctForm.balance" placeholder="负债填正数" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="acctDialog = false">取消</el-button><el-button type="primary" @click="saveAcct">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<style scoped>

.page-title { font-size: 22px; font-weight: 700; margin-bottom: 20px; }
.cards-row { display: flex; gap: 12px; flex-wrap: wrap; }
.bal-card {
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 16px 20px; min-width: 140px; flex: 1;
}
.bal-card.highlight { border: 1px solid var(--accent); }
.bal-label { font-size: 12px; color: var(--text-muted); margin-bottom: 4px; }
.bal-value { font-size: clamp(16px, 2.2vw, 22px); font-weight: 700; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.panel-title { font-size: 14px; font-weight: 600; color: var(--text-primary); margin-bottom: 12px; }
.empty { text-align: center; padding: 24px; color: var(--text-muted); font-size: 13px; }
</style>
