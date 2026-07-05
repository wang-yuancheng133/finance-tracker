<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { PredictionData } from "@/types/finance";

use([LineChart, GridComponent, TooltipComponent, CanvasRenderer]);

const props = defineProps<{ data: PredictionData }>();

const option = computed(() => ({
  tooltip: { trigger: "axis" as const },
  grid: { left: 50, right: 24, top: 8, bottom: 28 },
  xAxis: {
    type: "category" as const,
    data: props.data.predictions.map((p) => p.ds),
    axisLabel: { color: "#8e90a6", fontSize: 11 },
    axisLine: { lineStyle: { color: "#e8e9f0" } },
  },
  yAxis: {
    type: "value" as const,
    axisLabel: { color: "#8e90a6", fontSize: 11, formatter: "¥{value}" },
    splitLine: { lineStyle: { color: "#f0f1f5" } },
  },
  series: [
    {
      name: "预测支出", type: "line",
      data: props.data.predictions.map((p) => p.yhat),
      lineStyle: { color: "#3366ff", width: 2.5 },
      itemStyle: { color: "#3366ff" },
      symbolSize: 6,
      areaStyle: { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1,
        colorStops: [{ offset: 0, color: "rgba(51,102,255,0.12)" }, { offset: 1, color: "rgba(51,102,255,0.01)" }] } },
    },
    {
      name: "上限", type: "line",
      data: props.data.predictions.map((p) => p.yhat_upper),
      lineStyle: { color: "rgba(51,102,255,0.25)", type: "dashed", width: 1 },
      showSymbol: false,
    },
    {
      name: "下限", type: "line",
      data: props.data.predictions.map((p) => p.yhat_lower),
      lineStyle: { color: "rgba(51,102,255,0.25)", type: "dashed", width: 1 },
      showSymbol: false,
    },
  ],
}));
</script>

<template><VChart :option="option" autoresize /></template>
