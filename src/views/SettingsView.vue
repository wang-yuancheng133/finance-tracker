<script setup lang="ts">
import { ref, onMounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Plus, Edit, Delete } from "@element-plus/icons-vue";
import {
  fetchCategories, createCategory, updateCategory, deleteCategory, fetchCategoryUsage,
  fetchTags, createTag, deleteTag,
  autoCategorize, scanDuplicates, exportCsvUrl
} from "@/api/financeApi";
import { useFinanceStore } from "@/stores/useFinanceStore";
import type { FinanceCategory } from "@/types/finance";

const store = useFinanceStore();
const activeTab = ref("categories");

// ── 分类 ──
const categories = ref<FinanceCategory[]>([]);
const catDialog = ref(false);
const editingCat = ref<FinanceCategory | null>(null);
const catForm = ref({ name: "", type: 1, keywords: "", color: "#3366ff", parent_id: 0 });

function topCats() { return categories.value.filter(c => !c.parent_id).sort((a,b) => a.sort_order - b.sort_order); }
function childrenOf(id: number) { return categories.value.filter(c => c.parent_id === id).sort((a,b) => a.sort_order - b.sort_order); }

async function loadCategories() { categories.value = (await fetchCategories()).categories; }
function openCatDialog(c?: FinanceCategory) {
  editingCat.value = c || null;
  catForm.value = c ? { name: c.name, type: c.type, keywords: c.keywords, color: c.color, parent_id: c.parent_id } : { name: "", type: 1, keywords: "", color: "#3366ff", parent_id: 0 };
  catDialog.value = true;
}
async function saveCat() {
  if (!catForm.value.name) { ElMessage.warning("请输入分类名"); return; }
  editingCat.value ? await updateCategory(editingCat.value.id, catForm.value) : await createCategory(catForm.value);
  catDialog.value = false; loadCategories(); store.reset(); await store.load();
}
async function delCat(id: number) {
  try {
    const usage = await fetchCategoryUsage(id);
    const parts = [`确定删除该分类？`];
    if (usage.transaction_count > 0) parts.push(`将影响 ${usage.transaction_count} 条关联交易`);
    if (usage.child_count > 0) parts.push(`${usage.child_count} 个子分类将移出`);
    await ElMessageBox.confirm(parts.join('，') + '。', "确认删除", { type: "warning" });
    await deleteCategory(id); loadCategories(); store.reset(); await store.load();
  } catch { /* cancel */ }
}

// ── 标签 ──
const tags = ref<{id:number,name:string,color:string}[]>([]);
const tagAdding = ref(false);
const tagName = ref("");
const tagColor = ref("#00d4ff");

async function loadTags() { try { tags.value = (await fetchTags()).tags; } catch {} }
async function addTag() {
  if (!tagName.value.trim()) { ElMessage.warning("标签名不能为空"); return; }
  try { await createTag(tagName.value.trim(), tagColor.value); tagName.value = ""; tagColor.value = "#00d4ff"; tagAdding.value = false; loadTags(); }
  catch (e: unknown) { ElMessage.warning((e as Error).message); }
}
async function removeTag(id: number) {
  try { await ElMessageBox.confirm("删除标签？"); await deleteTag(id); loadTags(); } catch { /* */ }
}

// ── 数据 ──
function handleExport() {
  const now = new Date();
  window.open(exportCsvUrl({ year: now.getFullYear(), month: now.getMonth() + 1 }), "_blank");
}
async function handleAutoCat() {
  try { const r = await autoCategorize(); ElMessage.success("已分类 " + r.categorized + " 条"); } catch (e: unknown) { ElMessage.warning((e as Error).message); }
}
async function handleDedup() {
  try { const r = await scanDuplicates(); ElMessage.success("找到 " + r.found + " 组重复，标记 " + r.marked + " 条"); } catch (e: unknown) { ElMessage.warning((e as Error).message); }
}

onMounted(async () => { await store.load(); await Promise.all([loadCategories(), loadTags()]); });
</script>

<template>
  <div class="page-container narrow">
    <h2 class="page-title">系统设置</h2>
    <el-tabs v-model="activeTab">
      <el-tab-pane label="分类管理" name="categories" />
      <el-tab-pane label="标签管理" name="tags" />
      <el-tab-pane label="数据工具" name="data" />
    </el-tabs>

    <!-- 分类管理 -->
    <div v-if="activeTab === 'categories'">
      <el-button :icon="Plus" size="small" @click="openCatDialog()" style="margin-bottom:12px">添加分类</el-button>
      <div class="cat-grid">
        <div v-for="p in topCats()" :key="p.id" class="cat-card">
          <div class="cat-card-header">
            <span class="color-dot" :style="{ background: p.color }"></span>
            <span class="cat-name">{{ p.name }}</span>
            <el-tag size="small">{{ p.type === 1 ? '支出' : '收入' }}</el-tag>
            <span class="cat-actions">
              <el-button :icon="Edit" size="small" text @click="openCatDialog(p)" />
              <el-button :icon="Delete" size="small" text @click="delCat(p.id)" />
            </span>
          </div>
          <div v-for="c in childrenOf(p.id)" :key="c.id" class="cat-child-row">
            <span class="color-dot small" :style="{ background: c.color }"></span>
            <span class="cat-child-name">{{ c.name }}</span>
            <span class="cat-kw" :title="c.keywords">{{ c.keywords }}</span>
            <span class="cat-actions">
              <el-button :icon="Edit" size="small" text @click="openCatDialog(c)" />
              <el-button :icon="Delete" size="small" text @click="delCat(c.id)" />
            </span>
          </div>
        </div>
      </div>
    </div>

    <!-- 标签管理 -->
    <div v-if="activeTab === 'tags'">
      <div style="margin-bottom:12px">
        <el-button v-if="!tagAdding" size="small" @click="tagAdding = true">+ 添加标签</el-button>
        <span v-else style="display:flex;gap:8px;align-items:center">
          <el-input v-model="tagName" size="small" placeholder="标签名" style="width:120px" @keyup.enter="addTag" />
          <el-color-picker v-model="tagColor" size="small" />
          <el-button size="small" type="primary" @click="addTag">确定</el-button>
          <el-button size="small" @click="tagAdding = false">取消</el-button>
        </span>
      </div>
      <div v-if="tags.length === 0" style="text-align:center;padding:32px;color:var(--text-muted)">暂无标签，点击添加</div>
      <div v-else class="tag-list">
        <span v-for="t in tags" :key="t.id" class="tag-chip" :style="{ background: t.color + '20', color: t.color, borderColor: t.color }">
          {{ t.name }}
          <el-icon :size="12" style="cursor:pointer;margin-left:4px" @click="removeTag(t.id)"><Delete /></el-icon>
        </span>
      </div>
    </div>

    <!-- 数据工具 -->
    <div v-if="activeTab === 'data'" class="data-tools">
      <div class="tool-card" @click="handleAutoCat">
        <div><strong>重新自动分类</strong></div>
        <div class="tool-desc">对所有未分类交易执行关键词匹配</div>
      </div>
      <div class="tool-card" @click="handleDedup">
        <div><strong>扫描重复交易</strong></div>
        <div class="tool-desc">跨账户检测同日同金额的重复记录</div>
      </div>
      <div class="tool-card" @click="handleExport">
        <div><strong>导出 CSV</strong></div>
        <div class="tool-desc">导出本月全部交易记录为 CSV 文件</div>
      </div>
    </div>

    <!-- 分类弹窗 -->
    <el-dialog v-model="catDialog" :title="editingCat ? '编辑分类' : '添加分类'" width="400px">
      <el-form label-position="top">
        <el-form-item label="名称"><el-input v-model="catForm.name" /></el-form-item>
        <el-form-item label="类型"><el-radio-group v-model="catForm.type"><el-radio :value="1">支出</el-radio><el-radio :value="2">收入</el-radio></el-radio-group></el-form-item>
        <el-form-item label="关键词（逗号分隔）"><el-input v-model="catForm.keywords" placeholder="美团, 饿了么, 外卖" /></el-form-item>
        <el-form-item label="颜色"><el-color-picker v-model="catForm.color" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="catDialog = false">取消</el-button><el-button type="primary" @click="saveCat">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<style scoped>
.page-title { font-size: 22px; font-weight: 700; margin-bottom: 20px; }

.cat-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 12px; }
.cat-card { background: #fafbfc; border: 1px solid var(--border); border-radius: var(--radius); padding: 10px 14px; }
.cat-card-header { display: flex; align-items: center; gap: 8px; }
.cat-child-row { display: flex; align-items: center; gap: 8px; padding: 6px 0 6px 16px; border-bottom: 1px solid var(--border-light); font-size: 13px; }
.cat-child-row:last-child { border-bottom: none; padding-bottom: 0; }
.cat-actions { display: flex; align-items: center; gap: 0; margin-left: auto; flex-shrink: 0; white-space: nowrap; }
.color-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
.color-dot.small { width: 7px; height: 7px; }
.cat-name { font-size: 14px; font-weight: 500; white-space: nowrap; }
.cat-child-name { font-size: 13px; font-weight: 500; white-space: nowrap; min-width: 50px; }
.cat-kw { font-size: 11px; color: var(--text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; min-width: 0; }

.tag-list { display: flex; flex-wrap: wrap; gap: 8px; }
.tag-chip {
  display: inline-flex; align-items: center;
  padding: 4px 12px; border-radius: 20px;
  font-size: 13px; border: 1px solid;
}

.data-tools { display: flex; gap: 12px; }
.tool-card {
  flex: 1; padding: 20px; border: 1px solid var(--border); border-radius: var(--radius);
  cursor: pointer; transition: all 0.15s;
}
.tool-card:hover { border-color: var(--accent); background: var(--accent-light); }
.tool-desc { font-size: 12px; color: var(--text-muted); margin-top: 4px; }
</style>
