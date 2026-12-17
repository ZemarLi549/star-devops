<template>
  <!--
    子应用实际渲染在 AppMain 里的 #sub_app（那里才是 qiankun 的容器）。
    这里**不要**再放一个 id="sub_app"：重复 id 会让 qiankun 的容器选择器
    querySelector('#sub_app') 命中另一个节点，子应用就渲染到看不见的地方。
  -->
</template>
<script setup lang="ts">
import { start } from "qiankun";
import { onMounted } from "vue";
onMounted(() => {
  // 禁用全量预取，避免未进入子应用前触发旧服务请求。
  start({
    prefetch: false,
    // 样式隔离：qiankun 2.10 **忽略每个子应用自己的 sandbox 配置**，
    // 只认 start() 的全局配置。开了 strictStyleIsolation 才会用 Shadow DOM，
    // 子应用的 Tailwind 全局样式才不会泄漏到门户把门户布局冲掉。
    sandbox: { strictStyleIsolation: true },
  }); // 3. 启动微服务
});
</script>
