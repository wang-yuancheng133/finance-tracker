<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { BarChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { MonthlyItem } from "@/types/finance";

use([BarChart, GridComponent, TooltipComponent, CanvasRenderer]);

const props = defineProps<{ data: MonthlyItem[] }>();

const option = computed(() => {
  const expenses = props.data.map((d) => +(d.expense / 100).toFixed(0));
  const incomes = props.data.map((d) => +(d.income / 100).toFixed(0));

  // 计算合理 Y 轴上限：排除极端异常值
  const allValues = [...expenses, ...incomes].filter((v) => v > 0);
  allValues.sort((a, b) => a - b);
  const median = allValues.length > 0 ? allValues[Math.floor(allValues.length / 2)] : 0;
  // 上限 = median * 3，至少覆盖 95% 的正常数据
  const cap = Math.max(median * 3, 1000);

  const cappedExpenses = expenses.map((v) => (v > cap ? { value: cap, fullValue: v, capped: true } : v));
  const cappedIncomes = incomes.map((v) => (v > cap ? { value: cap, fullValue: v, capped: true } : v));
  const outlierCount = cappedExpenses.filter((v: any) => v.capped).length + cappedIncomes.filter((v: any) => v.capped).length;

  return {
    tooltip: {
      trigger: "axis" as const,
      formatter: (params: any) => {
        let html = params[0]?.axisValue + "<br/>";
        for (const p of params) {
          const actualVal = p.data?.fullValue || p.value;
          html += `${p.marker} ${p.seriesName}: ¥${actualVal.toLocaleString()}`;
          if (p.data?.capped) html += " (异常值)";
          html += "<br/>";
        }
        return html;
      },
    },
    grid: { left: 44, right: 16, top: 8, bottom: 28 },
    xAxis: {
      type: "category" as const,
      data: props.data.map((d) => d.period.slice(2)),
      axisLabel: { color: "#8e90a6", fontSize: 11 },
      axisLine: { lineStyle: { color: "#e8e9f0" } },
    },
    yAxis: {
      type: "value" as const,
      max: cap,
      axisLabel: { color: "#8e90a6", fontSize: 11, formatter: (v: number) => (v / 10000).toFixed(1) + "w" },
      splitLine: { lineStyle: { color: "#f0f1f5" } },
    },
    series: [
      {
        name: "支出", type: "bar",
        data: cappedExpenses,
        itemStyle: { color: "#ff4d4f", borderRadius: [4, 4, 0, 0] },
        barMaxWidth: 24,
        markLine: outlierCount > 0 ? { silent: true, symbol: "none", label: { show: true, formatter: `${outlierCount}个月超上限`, position: "end", fontSize: 10, color: "#8e90a6" }, lineStyle: { color: "#ff4d4f", type: "dashed", width: 1 }, data: [{ yAxis: cap }] } : undefined,
      },
      {
        name: "收入", type: "bar",
        data: cappedIncomes,
        itemStyle: { color: "#00b578", borderRadius: [4, 4, 0, 0] },
        barMaxWidth: 24,
      },
    ],
  };
});
</script>

<template><VChart :option="option" autoresize /></template>
