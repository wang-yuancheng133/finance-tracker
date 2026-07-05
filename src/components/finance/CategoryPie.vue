<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { PieChart } from "echarts/charts";
import { TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { CategoryItem } from "@/types/finance";

use([PieChart, TooltipComponent, CanvasRenderer]);

const props = defineProps<{ data: CategoryItem[] }>();
const emit = defineEmits<{ "category-click": [item: CategoryItem] }>();

const option = computed(() => ({
  tooltip: { trigger: "item" as const, formatter: "{b}: ¥{c} ({d}%)" },
  series: [{
    type: "pie", radius: ["50%", "78%"], center: ["50%", "52%"],
    itemStyle: { borderRadius: 3, borderColor: "#fff", borderWidth: 2 },
    label: { color: "#555770", fontSize: 11, formatter: "{b}\n{d}%" },
    data: props.data.map((d) => ({
      name: d.category_name, value: +(d.amount / 100).toFixed(2),
      itemStyle: { color: d.category_color || "#3366ff" },
      _cat: d,
    })),
  }],
}));

function onChartClick(params: any) {
  if (params.data?._cat) emit("category-click", params.data._cat);
}
</script>

<template><VChart :option="option" autoresize @click="onChartClick" /></template>
