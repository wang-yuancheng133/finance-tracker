import { defineStore } from "pinia";
import { ref, computed } from "vue";
import { fetchCategories, fetchAccounts } from "@/api/financeApi";
import type { FinanceCategory, FinanceAccount } from "@/types/finance";

export const useFinanceStore = defineStore("finance", () => {
  const categories = ref<FinanceCategory[]>([]);
  const accounts = ref<FinanceAccount[]>([]);
  const loaded = ref(false);

  const categoryMap = computed(() => {
    const m: Record<number, FinanceCategory> = {};
    for (const c of categories.value) m[c.id] = c;
    return m;
  });

  const expenseCategories = computed(() =>
    categories.value.filter((c) => c.type === 1)
  );

  const incomeCategories = computed(() =>
    categories.value.filter((c) => c.type === 2)
  );

  async function load() {
    if (loaded.value) return;
    const [cats, accts] = await Promise.all([fetchCategories(), fetchAccounts()]);
    categories.value = cats.categories;
    accounts.value = accts.accounts;
    loaded.value = true;
  }

  function reset() {
    loaded.value = false;
  }

  return { categories, accounts, categoryMap, expenseCategories, incomeCategories, loaded, load, reset };
});
