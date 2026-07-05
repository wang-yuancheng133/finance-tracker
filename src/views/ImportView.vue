<script setup lang="ts">
import { ref } from "vue";
import { ElMessage } from "element-plus";
import { UploadFilled } from "@element-plus/icons-vue";
import { parseCSV, confirmImport, fetchImportLogs, scanDuplicates } from "@/api/financeApi";
import { fmtYuan } from "@/utils/format";
import type { ImportParseResult, ImportLog } from "@/types/finance";

const uploading = ref(false);
const result = ref<ImportParseResult | null>(null);
const logs = ref<ImportLog[]>([]);
const logsVisible = ref(false);
const scanning = ref(false);
const confirming = ref(false);
const importResult = ref<{imported:number,skipped:number,duplicates:number,uncategorized:number}|null>(null);

async function handleFile(file: File) {
  uploading.value = true; result.value = null;
  try {
    const r = await parseCSV(file);
    result.value = r;
    ElMessage.success(`解析完成：${r.total_rows} 条，${r.categorized_count} 条已分类`);
  } catch (e: unknown) { ElMessage.error((e as Error).message); }
  finally { uploading.value = false; }
}

async function loadLogs() {
  logsVisible.value = true;
  try { logs.value = (await fetchImportLogs()).logs; } catch { /* */ }
}

async function handleDedup() {
  scanning.value = true;
  try { const r = await scanDuplicates(); ElMessage.success(`去重：找到 ${r.found} 组，标记 ${r.marked} 条`); }
  catch (e: unknown) { ElMessage.error((e as Error).message); }
  finally { scanning.value = false; }
}

async function handleConfirm() {
  if (!result.value) return;
  confirming.value = true;
  try {
    const r = await confirmImport(result.value.batch_id, {});
    importResult.value = r;
    ElMessage.success(`入库：${r.imported} 条，跳过 ${r.skipped} 条重复`);
  } catch (e: unknown) { ElMessage.error((e as Error).message); }
  finally { confirming.value = false; }
}

</script>

<template>
  <div class="page-container narrow">
    <h2 class="page-title">导入账单</h2>

    <el-upload class="upload-zone" drag :auto-upload="false" :show-file-list="false"
      :on-change="(f: any) => handleFile(f.raw as File)" accept=".csv">
      <el-icon :size="40" color="var(--accent)"><UploadFilled /></el-icon>
      <div class="upload-text">拖拽 CSV 文件到此处</div>
      <div class="upload-hint">支持微信 / 支付宝 / 银行流水账单</div>
    </el-upload>

    <div v-loading="uploading" style="min-height:80px">
      <div v-if="result" class="result-box">
        <div class="result-header">
          <el-tag :type="result.detected === 'unknown' ? 'warning' : 'success'" size="small">
            {{ result.detected === 'wechat' ? '微信' : result.detected === 'alipay' ? '支付宝' : result.detected === 'bank' ? '银行' : result.detected }}
          </el-tag>
          <span>共 {{ result.total_rows }} 条</span>
          <span class="stat-ok">已分类 {{ result.categorized_count }}</span>
          <span v-if="result.duplicate_count" class="stat-warn">疑似重复 {{ result.duplicate_count }}</span>
        </div>

        <el-table :data="result.preview_rows" size="small" max-height="400" stripe
          :row-style="({row}: any) => row.is_duplicate ? { opacity: 0.5 } : {}">
          <el-table-column prop="date" label="日期" width="100" />
          <el-table-column label="金额" width="110">
            <template #default="{row}">
              <span :style="{ color: row.amount < 0 ? 'var(--red)' : 'var(--green)' }" class="mono">
                {{ row.amount < 0 ? '-' : '+' }}¥{{ row.amount_yuan }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="counterparty" label="商户" min-width="140" />
          <el-table-column prop="description" label="描述" min-width="100" />
          <el-table-column label="分类" width="90">
            <template #default="{row}">
              <el-tag size="small" v-if="row.category">{{ row.category }}</el-tag>
              <span v-else class="text-muted">--</span>
            </template>
          </el-table-column>
          <el-table-column prop="source_type" label="来源" width="60" />
        </el-table>
      </div>
    </div>

    <div class="tools">
      <el-button type="primary" @click="handleConfirm" :loading="confirming" :disabled="!result">确认入库</el-button>
      <el-button @click="handleDedup" :loading="scanning">扫描重复交易</el-button>
      <el-button @click="loadLogs" text>导入历史</el-button>
      <span v-if="importResult" class="import-done">
        入库 {{ importResult.imported }} 条，跳过 {{ importResult.skipped }} 重复
        <span v-if="importResult.uncategorized > 0">，{{ importResult.uncategorized }} 条待分类</span>
      </span>
    </div>

    <div v-if="logsVisible" class="logs-box">
      <h3>导入历史</h3>
      <el-table :data="logs" size="small">
        <el-table-column prop="created_at" label="时间" width="170" />
        <el-table-column prop="file_name" label="文件名" />
        <el-table-column prop="source_type" label="来源" width="70" />
        <el-table-column prop="total_rows" label="总" width="50" />
        <el-table-column prop="imported_rows" label="成功" width="50" />
        <el-table-column prop="duplicate_rows" label="重复" width="50" />
      </el-table>
    </div>
  </div>
</template>

<style scoped>

.page-title { font-size: 22px; font-weight: 700; margin-bottom: 24px; }

.upload-zone :deep(.el-upload-dragger) {
  background: #fafbfc; border: 2px dashed #d4d6e0; border-radius: var(--radius); padding: 36px;
}
.upload-text { font-size: 15px; color: var(--text-primary); margin-top: 12px; font-weight: 500; }
.upload-hint { font-size: 13px; color: var(--text-muted); margin-top: 4px; }
.upload-zone :deep(.el-upload-dragger.is-dragover) { background: var(--accent-light); border-color: var(--accent); }

.result-box { margin-top: 20px; }
.result-header { display: flex; gap: 16px; align-items: center; margin-bottom: 12px; font-size: 13px; color: var(--text-secondary); }
.stat-ok { color: var(--green); }
.stat-warn { color: var(--yellow); }

.tools { margin-top: 20px; display: flex; gap: 12px; }
.logs-box { margin-top: 24px; }
.logs-box h3 { font-size: 15px; font-weight: 600; margin-bottom: 12px; color: var(--text-primary); }
.text-muted { color: var(--text-muted); font-size: 12px; }
</style>
