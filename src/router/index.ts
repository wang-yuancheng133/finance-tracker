import { createRouter, createWebHistory } from "vue-router";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", redirect: "/dashboard" },
    { path: "/dashboard", name: "dashboard", component: () => import("@/views/DashboardView.vue") },
    { path: "/import", name: "import", component: () => import("@/views/ImportView.vue") },
    { path: "/transactions", name: "transactions", component: () => import("@/views/TransactionsView.vue") },
    { path: "/budgets", name: "budgets", component: () => import("@/views/BudgetView.vue") },
    { path: "/recurring", name: "recurring", component: () => import("@/views/RecurringView.vue") },
    { path: "/assets", name: "assets", component: () => import("@/views/AssetsView.vue") },
    { path: "/settings", name: "settings", component: () => import("@/views/SettingsView.vue") },
    { path: "/:pathMatch(.*)*", redirect: "/dashboard" },
  ],
});

export default router;
