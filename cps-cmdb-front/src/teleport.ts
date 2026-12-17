import { ref } from "vue";

/**
 * element-plus 浮层（select 下拉 / dropdown / popover / tooltip）的挂载点。
 *
 * 为什么必须改：
 * element-plus 的浮层默认 **teleport 到 document.body**。本应用作为 qiankun
 * 子应用跑在门户里，门户开了 `strictStyleIsolation` → 子应用的 CSS 在
 * **Shadow DOM** 里。浮层一旦跑到 body：
 *   - 匹配不到子应用样式表里的任何规则（element-plus 的组件样式也在里面）；
 *   - 拿不到 `--el-*` 变量（它们定义在 `:root` 上，影子树里 `:root` 不匹配）；
 * 结果就是**下拉框背景透明、没有边框、没有阴影**。
 *
 * 所以把浮层挂回**影子树内**的锚点（应用根节点 #app）：
 *   - 仍在影子树里 → 样式和变量都拿得到 ✓
 *   - #app 是 .cmdb-page 的兄弟节点，不在 overflow:auto 的滚动容器里
 *     → 下拉不会被裁掉 ✓
 */
export const teleportTarget = ref<HTMLElement | undefined>(undefined);

/** 设置浮层锚点（应用挂载前调用） */
export function setTeleportTarget(el?: HTMLElement): void {
  teleportTarget.value = el;
}
