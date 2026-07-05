/** 金额：分 → 元，格式化 */
export function fmtYuan(fen: number, decimals = 2): string {
  return (fen / 100).toLocaleString("zh-CN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}
