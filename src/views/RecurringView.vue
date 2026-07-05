<script setup lang="ts">
import { ref, onMounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Plus, Edit, Delete } from "@element-plus/icons-vue";
import {
  fetchRecurring, createRecurring, updateRecurring, deleteRecurring,
  executeRecurring, backfillRecurring, confirmBackfill,
} from "@/api/financeApi";
import { useFinanceStore } from "@/stores/useFinanceStore";
import type { RecurringItem } from "@/types/finance";
import { fmtYuan } from "@/utils/format";

const store = useFinanceStore();
const recurring = ref<RecurringItem[]>([]);
const loading = ref(false);

const recDialog = ref(false);
const editingRec = ref<RecurringItem | null>(null);
const recForm = ref({ name: "", amount: "", type: 1, frequency: "monthly", day_of_month: 1, next_date: "", category_id: null as number | null, account_id: null as number | null });
const recSaving = ref(false);
const executing = ref(false);

// 补录
const bfDialog = ref(false);
const bfItems = ref<{date: string, amount: number, name: string, type: number}[]>([]);
const bfRecId = ref(0);
const bfSaving = ref(false);

async function loadRecurring() {
  loading.value = true;
  try { recurring.value = (await fetchRecurring()).items; }
  catch (e: unknown) { ElMessage.warning((e as Error).message); }
  finally { loading.value = false; }
}

function openRecDialog(r?: RecurringItem) {
  editingRec.value = r || null;
  if (r) {
    recForm.value = {
      name: r.name, amount: String(r.amount / 100), type: r.type,
      frequency: r.frequency, day_of_month: r.day_of_month,
      next_date: r.next_date || "", category_id: r.category_id, account_id: r.account_id,
    };
  } else {
    const now = new Date();
    const d = new Date(now.getFullYear(), now.getMonth(), 1);
    d.setMonth(d.getMonth() + 1);
    recForm.value = { name: "", amount: "", type: 1, frequency: "monthly", day_of_month: 1, next_date: d.toISOString().slice(0, 10), category_id: null, account_id: null };
  }
  recDialog.value = true;
}

async function saveRec() {
  if (!recForm.value.name || !recForm.value.amount) { ElMessage.warning("名称和金额必填"); return; }
  recSaving.value = true;
  try {
    const d = { ...recForm.value, amount: parseFloat(recForm.value.amount), category_id: recForm.value.category_id, account_id: recForm.value.account_id };
    editingRec.value ? await updateRecurring(editingRec.value.id, d) : await createRecurring(d);
    recDialog.value = false; loadRecurring();
  } catch (e: unknown) { ElMessage.warning((e as Error).message); }
  finally { recSaving.value = false; }
}

async function delRec(id: number) {
  try { await ElMessageBox.confirm("删除？"); await deleteRecurring(id); loadRecurring(); } catch { /* cancel */ }
}

async function handleExecute() {
  executing.value = true;
  try { const r = await executeRecurring(); ElMessage.success("已执行 " + r.executed + " 笔"); loadRecurring(); }
  catch (e: unknown) { ElMessage.warning((e as Error).message); }
  finally { executing.value = false; }
}

async function handleBackfill(rec: RecurringItem) {
  try {
    const m = await ElMessageBox.prompt("补录过去几个月？", "补录历史", { inputValue: "12", inputType: "number" });
    const r = await backfillRecurring(rec.id, parseInt(m.value));
    bfItems.value = r.preview;
    bfRecId.value = rec.id;
    bfDialog.value = true;
  } catch { /* cancel */ }
}

async function confirmBf() {
  bfSaving.value = true;
  try {
    const r = await confirmBackfill(bfRecId.value, bfItems.value.map(i => ({ date: i.date, amount: i.amount })));
    ElMessage.success("已补录 " + r.created + " 笔");
    bfDialog.value = false; loadRecurring();
  } catch (e: unknown) { ElMessage.warning((e as Error).message); }
  finally { bfSaving.value = false; }
}

onMounted(async () => { await store.load(); await loadRecurring(); });
</script>

<template>
  <div class="page-container wide">
    <div class="page-header">
      <h2 class="page-title">定时收支</h2>
      <div style="display:flex;gap:8px">
        <el-button :icon="Plus" size="small" type="primary" @click="openRecDialog()">添加</el-button>
        <el-button size="small" type="success" :loading="executing" @click="handleExecute">执行到期项</el-button>
      </div>
    </div>

    <div v-loading="loading">
      <div v-if="recurring.length === 0" style="text-align:center;padding:48px;color:var(--text-muted)">
        暂无定时收支。添加后系统会显示即将到期的账单提醒。
      </div>

      <el-table v-else :data="recurring" size="small" stripe>
        <el-table-column prop="name" label="名称" min-width="120" />
        <el-table-column label="类型" width="70">
          <template #default="{row}">
            <el-tag :type="row.type === 1 ? 'danger' : 'success'" size="small">{{ row.type === 1 ? '支出' : '收入' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="金额" width="120">
          <template #default="{row}"><span class="mono">¥{{ fmtYuan(row.amount) }}</span></template>
        </el-table-column>
        <el-table-column label="周期" width="110">
          <template #default="{row}">{{ row.frequency === 'monthly' ? '每月' + row.day_of_month + '号' : '每周' }}</template>
        </el-table-column>
        <el-table-column prop="next_date" label="下次执行" width="110" />
        <el-table-column prop="category_name" label="分类" width="80" />
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{row}">
            <el-button :icon="Edit" size="small" text @click="openRecDialog(row)" />
            <el-button size="small" text @click="handleBackfill(row)" style="font-size:11px">补录</el-button>
            <el-button :icon="Delete" size="small" text @click="delRec(row.id)" />
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 添加/编辑弹窗 -->
    <el-dialog v-model="recDialog" :title="editingRec ? '编辑定时收支' : '添加定时收支'" width="440px">
      <el-form label-position="top">
        <el-form-item label="名称"><el-input v-model="recForm.name" placeholder="如：每月工资" /></el-form-item>
        <el-form-item label="类型">
          <el-radio-group v-model="recForm.type">
            <el-radio-button :value="1">支出</el-radio-button>
            <el-radio-button :value="2">收入</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="金额（元）"><el-input v-model="recForm.amount" /></el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="周期">
              <el-select v-model="recForm.frequency" style="width:100%">
                <el-option label="每月" value="monthly" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="日期">
              <el-input-number v-model="recForm.day_of_month" :min="1" :max="28" style="width:100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="下次执行">
          <el-date-picker v-model="recForm.next_date" type="date" placeholder="选择日期" style="width:100%" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="分类">
              <el-select v-model="recForm.category_id" clearable style="width:100%">
                <el-option v-for="c in [...store.expenseCategories, ...store.incomeCategories]" :key="c.id" :label="c.name" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="账户">
              <el-select v-model="recForm.account_id" clearable style="width:100%">
                <el-option v-for="a in store.accounts" :key="a.id" :label="a.name" :value="a.id" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="recDialog = false">取消</el-button>
        <el-button type="primary" :loading="recSaving" @click="saveRec">保存</el-button>
      </template>
    </el-dialog>

    <!-- 补录预览弹窗 -->
    <el-dialog v-model="bfDialog" title="补录预览" width="580px">
      <div style="margin-bottom:8px">
        <el-button size="small" @click="bfItems.push({ date: '', amount: 0, name: bfItems[0]?.name || '', type: bfItems[0]?.type || 1 })">+ 添加一行</el-button>
      </div>
      <el-table :data="bfItems" size="small" max-height="400">
        <el-table-column label="日期" width="125">
          <template #default="{row, $index}">
            <el-input v-model="bfItems[$index].date" size="small" style="width:108px" placeholder="YYYY-MM-DD" />
          </template>
        </el-table-column>
        <el-table-column prop="name" label="名称" width="100" />
        <el-table-column label="金额(元)" width="125">
          <template #default="{row, $index}">
            <el-input v-model="bfItems[$index].amount" size="small" style="width:105px" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="60">
          <template #default="{$index}">
            <el-button :icon="Delete" size="small" text @click="bfItems.splice($index, 1)" />
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="bfDialog = false">取消</el-button>
        <el-button type="primary" :loading="bfSaving" @click="confirmBf">确认补录 {{ bfItems.length }} 笔</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-title { font-size: 22px; font-weight: 700; }
</style>
