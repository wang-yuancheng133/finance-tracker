<script setup lang="ts">
import { computed } from "vue";

const props = withDefaults(defineProps<{ year: number; month?: number; mode?: "month" | "year" }>(), { month: 1, mode: "month" });
const emit = defineEmits<{ "update:year": [y: number]; "update:month": [m: number] }>();

const now = new Date();
const label = computed(() => (props.mode === "year" ? `${props.year}年` : `${props.year}年${props.month}月`));

const isCurrentPeriod = computed(() => {
  if (props.mode === "year") return props.year === now.getFullYear();
  return props.year === now.getFullYear() && props.month === now.getMonth() + 1;
});

// 内部 Date 对象，双向绑定到 el-date-picker，仅用于 UI
const pickerDate = computed({
  get: () => new Date(props.year, props.mode === "month" ? props.month - 1 : 0, 1),
  set: (val: Date) => {
    emit("update:year", val.getFullYear());
    if (props.mode === "month") emit("update:month", val.getMonth() + 1);
  },
});

function go(dir: number) {
  if (props.mode === "year") { emit("update:year", props.year + dir); return; }
  let m = props.month + dir, y = props.year;
  if (m < 1) { m = 12; y--; }
  if (m > 12) { m = 1; y++; }
  emit("update:year", y); emit("update:month", m);
}

function goCurrent() {
  emit("update:year", now.getFullYear());
  if (props.mode === "month") emit("update:month", now.getMonth() + 1);
}
</script>

<template>
  <div class="period-nav">
    <el-button size="small" text @click="go(-1)">←</el-button>
    <el-date-picker
      v-model="pickerDate"
      :type="mode === 'year' ? 'year' : 'month'"
      :clearable="false"
      :editable="false"
      popper-class="period-nav-popper"
      class="inline-picker"
    />
    <el-button size="small" text @click="go(1)">→</el-button>
    <el-button v-if="!isCurrentPeriod" size="small" text type="primary" @click="goCurrent">
      {{ mode === "year" ? "今年" : "今" }}
    </el-button>
  </div>
</template>

<style scoped>
.period-nav {
  display: flex; align-items: center; gap: 2px;
}

.inline-picker {
  width: auto;
}
.inline-picker :deep(.el-input__wrapper) {
  border: none !important;
  background: transparent !important;
  box-shadow: none !important;
  padding: 0 4px;
}
.inline-picker :deep(.el-input__inner) {
  font-family: var(--font-mono);
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  cursor: pointer;
  text-align: center;
  min-width: 90px;
}
.inline-picker :deep(.el-input__suffix)  { display: none; }
.inline-picker :deep(.el-input__prefix) { display: none; }
</style>
