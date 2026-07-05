<script setup lang="ts">
import { useRoute, useRouter } from "vue-router";
import { DataBoard, Upload, List, Wallet, Setting, CreditCard, Clock } from "@element-plus/icons-vue";
import { AccountBookOutlined } from "@ant-design/icons-vue";

const route = useRoute();
const router = useRouter();

interface NavItem { key: string; label: string; icon: typeof DataBoard; path: string; }

const navItems: NavItem[] = [
  { key: "dashboard", label: "仪表盘", icon: DataBoard, path: "/dashboard" },
  { key: "transactions", label: "交易流水", icon: List, path: "/transactions" },
  { key: "assets", label: "资产负债", icon: CreditCard, path: "/assets" },
  { key: "budgets", label: "预算管理", icon: Wallet, path: "/budgets" },
  { key: "recurring", label: "定时收支", icon: Clock, path: "/recurring" },
  { key: "import", label: "导入账单", icon: Upload, path: "/import" },
  { key: "settings", label: "系统设置", icon: Setting, path: "/settings" },
];

function isActive(item: NavItem) { return route.path.startsWith(item.path); }
function navigate(item: NavItem) { router.push(item.path); }
</script>

<template>
  <aside class="sidebar">
    <div class="sb-brand">
      <span class="sb-logo"><AccountBookOutlined :style="{fontSize:'24px',color:'var(--accent)'}" /></span>
      <span class="sb-title">记账本</span>
    </div>
    <nav class="sb-nav">
      <div v-for="item in navItems" :key="item.key"
        class="sb-item" :class="{ active: isActive(item) }"
        @click="navigate(item)">
        <el-icon :size="18"><component :is="item.icon" /></el-icon>
        <span class="sb-label">{{ item.label }}</span>
      </div>
    </nav>
  </aside>
</template>

<style scoped>
.sidebar {
  position: fixed; top: 0; left: 0; bottom: 0; width: 180px;
  background: #fff; border-right: 1px solid var(--border);
  display: flex; flex-direction: column; z-index: 100;
}
.sb-brand {
  display: flex; align-items: center; gap: 8px;
  padding: 20px 16px; border-bottom: 1px solid var(--border);
}
.sb-logo { font-size: 22px; }
.sb-title { font-size: 16px; font-weight: 700; color: var(--text-primary); }
.sb-nav { padding: 12px 8px; flex: 1; }
.sb-item {
  display: flex; align-items: center; gap: 10px;
  padding: 10px 12px; margin-bottom: 2px; border-radius: 8px;
  cursor: pointer; color: var(--text-secondary); transition: all 0.15s;
  font-size: 14px;
}
.sb-item:hover { background: var(--bg-hover); color: var(--text-primary); }
.sb-item.active { background: var(--accent-light); color: var(--accent); font-weight: 600; }
.sb-label { font-size: 14px; }
</style>
