<template>
  <div class="cmdb-page">
    <div class="page-header">
      <div class="title">
        <span class="title-text">CMDB 智能查询</span>
        <span class="title-sub">资源查询 · 拓扑下钻 · 个人/部门统计</span>
      </div>
      <el-select
        v-model="activeWorkspace"
        class="ws-select"
        placeholder="选择空间"
        @change="reloadAll"
      >
        <el-option
          v-for="w in workspaceList"
          :key="w.workSpaceId"
          :label="w.workSpaceName"
          :value="w.workSpaceId"
        />
      </el-select>
    </div>

    <!--
      CMDB 智能查询是门户的 **qiankun 微应用**：
      - 菜单统一在 cps-basic-app-front 的菜单目录（sys_menu）里定义，
        门户左侧导航负责跳转，这里只负责渲染当前路由对应的页面；
      - 路由 base 用门户挂载路径（/cmdb），页面路径与菜单目录一一对应
        （/cmdb/my、/cmdb/dept、/cmdb/resource、/cmdb/topo）；
      - 单独打开时（不嵌在门户里）才显示自己的导航，独立访问也能用。
    -->
    <div class="cmdb-layout">
      <aside v-if="standalone" class="cmdb-side">
        <div class="cmdb-side-title">CMDB 智能查询</div>
        <router-link
          v-for="it in PAGES"
          :key="it.name"
          :to="`/${it.name}`"
          class="cmdb-side-item"
          :class="{ active: isPage(it.name) }"
        >
          <el-icon><component :is="it.icon" /></el-icon>
          <span>{{ it.label }}</span>
        </router-link>
      </aside>
      <main class="cmdb-main">
      <!-- ============ 个人资源统计大盘 ============ -->
      <section v-show="isPage('my')" class="cmdb-section">
        <div v-loading="loading.my" class="pane">
          <el-row :gutter="16">
            <el-col :span="6">
              <div class="stat-card main">
                <div class="stat-label">我主责的资源</div>
                <div class="stat-value">{{ myStat.mainTotal || 0 }}</div>
                <div class="stat-tip">maintainer_a = 当前账号</div>
              </div>
            </el-col>
            <el-col :span="6">
              <div class="stat-card backup">
                <div class="stat-label">我备岗的资源</div>
                <div class="stat-value">{{ myStat.backupTotal || 0 }}</div>
                <div class="stat-tip">maintainer_b = 当前账号</div>
              </div>
            </el-col>
            <el-col :span="6">
              <div class="stat-card">
                <div class="stat-label">覆盖资源类型</div>
                <div class="stat-value">{{ (myStat.items || []).length }}</div>
                <div class="stat-tip">应用 / 数据库 / 中间件 / 虚机 / 物理机</div>
              </div>
            </el-col>
            <el-col :span="6">
              <div class="stat-card">
                <div class="stat-label">当前账号</div>
                <div class="stat-value small">{{ myStat.account || '-' }}</div>
                <div class="stat-tip">按 Token 实时解析</div>
              </div>
            </el-col>
          </el-row>

          <el-row :gutter="16" class="mt16">
            <el-col :span="12">
              <div class="panel">
                <div class="panel-title">主岗 / 备岗 资源分布</div>
                <div ref="myChartRef" class="chart"></div>
              </div>
            </el-col>
            <el-col :span="12">
              <div class="panel">
                <div class="panel-title">资源明细（点击下钻）</div>
                <el-table :data="myStat.items || []" size="small" @row-click="onMyRowClick">
                  <el-table-column prop="typeName" label="资源类型" />
                  <el-table-column label="主岗" width="80" align="center">
                    <template #default="{ row }">
                      <span class="num main">{{ row.mainCount }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column label="备岗" width="80" align="center">
                    <template #default="{ row }">
                      <span class="num backup">{{ row.backupCount }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column label="合计" width="80" align="center">
                    <template #default="{ row }">
                      <span class="num">{{ row.totalCount }}</span>
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </el-col>
          </el-row>
        </div>
      </section>

      <!-- ============ 部门统计大盘 ============ -->
      <section v-show="isPage('dept')" class="cmdb-section">
        <div v-loading="loading.dept" class="pane">
          <el-row :gutter="16">
            <el-col :span="7">
              <div class="panel dept-tree-panel">
                <div class="panel-title">部门（按层级路径聚合，含子部门）</div>
                <el-tree
                  :data="deptTree"
                  :props="{ label: 'deptName', children: 'child' }"
                  node-key="deptId"
                  highlight-current
                  default-expand-all
                  @node-click="onDeptClick"
                >
                  <template #default="{ data }">
                    <span class="tree-node">
                      {{ data.deptName }}
                      <em class="tree-count">{{ data.ci_count || 0 }}</em>
                    </span>
                  </template>
                </el-tree>
              </div>
            </el-col>
            <el-col :span="9">
              <div class="panel">
                <div class="panel-title">
                  {{ deptStat.dept ? deptStat.dept.path_name : '全部部门' }} · 资源分布
                </div>
                <div ref="deptChartRef" class="chart"></div>
              </div>
            </el-col>
            <el-col :span="8">
              <div class="panel">
                <div class="panel-title">
                  {{ deptStat.dept ? deptStat.dept.dept_name : '全部' }} · 子部门资源数
                </div>
                <el-table :data="deptStat.subDepts || []" size="small">
                  <el-table-column prop="pathName" label="部门路径" show-overflow-tooltip />
                  <el-table-column prop="totalCount" label="资源数" width="90" align="right" />
                </el-table>
              </div>
            </el-col>
          </el-row>
        </div>
      </section>

      <!-- ============ AI 对话（在 AI 能力平台统一做） ============ -->
      <section v-show="isPage('chat')" class="cmdb-section">
        <div class="pane">
          <el-result icon="info" title="对话查询已统一到 AI 能力平台">
            <template #sub-title>
              在平台里选择「CMDB 资源助手」能力包，就能直接问资源、拓扑、主备岗。
            </template>
            <template #extra>
              <el-button type="primary" @click="goPlatform">去 AI 能力平台</el-button>
            </template>
          </el-result>
        </div>
      </section>

      <!-- ============ 资源查询 + 拓扑 ============ -->
      <section v-show="isPage('resource')" class="cmdb-section">
        <div v-loading="loading.resource" class="pane">
          <div class="filter-bar">
            <el-select v-model="query.typeCode" placeholder="资源类型" clearable class="w180">
              <el-option
                v-for="t in ciTypes"
                :key="t.type_code"
                :label="t.type_name"
                :value="t.type_code"
              />
            </el-select>
            <el-select v-model="query.deptId" placeholder="所属部门" clearable class="w180">
              <el-option
                v-for="d in flatDepts"
                :key="d.deptId"
                :label="d.pathName || d.deptName"
                :value="d.deptId"
              />
            </el-select>
            <el-input
              v-model="query.keyword"
              placeholder="按名称 / 编码 / IP 搜索"
              clearable
              class="w240"
              @keyup.enter="loadResources"
            />
            <el-button type="primary" @click="loadResources">查询</el-button>
            <el-button @click="resetQuery">重置</el-button>
            <span class="total-hint">共 {{ resourceTotal }} 条</span>
          </div>

          <el-table
            :data="resources"
            size="small"
            stripe
            @row-click="onResourceClick"
          >
            <el-table-column prop="ci_name" label="资源名称" min-width="160" show-overflow-tooltip />
            <el-table-column prop="ci_code" label="编码" width="120" show-overflow-tooltip />
            <el-table-column prop="type_name" label="类型" width="100" />
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 'online' ? 'success' : 'info'" size="small">
                  {{ row.status === 'online' ? '在线' : '离线' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="maintainer_a" label="主岗" width="110" />
            <el-table-column prop="maintainer_b" label="备岗" width="110" />
            <el-table-column prop="path_name" label="部门路径" min-width="160" show-overflow-tooltip />
            <el-table-column prop="ip" label="IP" width="130" />
          </el-table>

          <el-pagination
            v-if="resourceTotal > 0"
            class="pagination"
            v-model:current-page="query.pageNo"
            v-model:page-size="query.pageSize"
            :page-sizes="[10, 20, 50, 100]"
            layout="total, sizes, prev, pager, next"
            :total="resourceTotal"
            @current-change="loadResources"
            @size-change="loadResources"
          />
        </div>
      </section>

      <!-- ============ 应用拓扑（整个应用一张图） ============ -->
      <section v-show="isPage('topo')" class="cmdb-section">
        <div class="pane">
          <div class="filter-bar">
            <el-select
              v-model="topoAppId"
              placeholder="选择应用"
              filterable
              class="w260"
              @change="loadAppTopo"
            >
              <el-option
                v-for="a in apps"
                :key="a.ci_id"
                :label="a.ci_name"
                :value="a.ci_id"
              />
            </el-select>
            <el-button @click="loadAppTopo">刷新</el-button>
            <span class="total-hint">{{ topoHint }}</span>
          </div>

          <div v-loading="loading.topo" ref="appTopoChartRef" class="app-topo-chart"></div>

          <div class="topo-legend">
            <span v-for="t in ciTypes" :key="t.type_code" class="legend-item">
              <i class="dot" :style="{ background: typeColor(t.type_code) }"></i>{{ t.type_name }}
            </span>
          </div>
        </div>
      </section>
      </main>
    </div>

    <!-- ============ 资源详情 ============ -->
    <el-drawer v-model="detailVisible" size="640px" :title="detail.ci_name || '资源详情'">
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="编码">{{ detail.ci_code }}</el-descriptions-item>
        <el-descriptions-item label="类型">{{ detail.type_name }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ detail.status }}</el-descriptions-item>
        <el-descriptions-item label="IP">{{ detail.ip || '-' }}</el-descriptions-item>
        <el-descriptions-item label="主岗">{{ detail.maintainer_a || '-' }}</el-descriptions-item>
        <el-descriptions-item label="备岗">{{ detail.maintainer_b || '-' }}</el-descriptions-item>
        <el-descriptions-item label="部门" :span="2">{{ detail.path_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="项目" :span="2">{{ detail.project_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="扩展属性" :span="2">
          <pre class="attr-json">{{ JSON.stringify(detail.attr_data || {}, null, 2) }}</pre>
        </el-descriptions-item>
      </el-descriptions>

      <div class="panel mt16">
        <div class="panel-title">关联资源</div>
        <el-table :data="detail.relations || []" size="small">
          <el-table-column prop="rel_name" label="关系" width="130" />
          <el-table-column prop="to_ci_name" label="目标资源" />
          <el-table-column prop="to_type_name" label="类型" width="100" />
          <el-table-column prop="to_maintainer_a" label="主岗" width="110" />
        </el-table>
      </div>
    </el-drawer>

  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, onBeforeUnmount, watch, nextTick } from "vue";
import { useRoute, useRouter } from "vue-router";
import { qiankunWindow } from "vite-plugin-qiankun/dist/helper";
import { OfficeBuilding, Search, Share, User } from "@element-plus/icons-vue";
import * as echarts from "echarts";
import { createMeta2d, Mode, type Meta2d } from "@meta2d/core";
import {
  ciTypes, deptTree, ciList, ciDetail, ciRelations, appTopo, appList,
  statMy, statDept, search,
} from "./api";
import { ElMessage } from "element-plus";

// 支持用 ?tab=topo 直接打开「应用拓扑」（方便收藏/外链）
/** 左侧导航（后续扩页面只改这里） */
const PAGES = [
  { name: "my", label: "个人资源统计", icon: User },
  { name: "dept", label: "部门资源统计", icon: OfficeBuilding },
  { name: "resource", label: "资源查询", icon: Search },
  { name: "topo", label: "应用拓扑", icon: Share },
];

const route = useRoute();
const router = useRouter();
/**
 * 独立访问（没嵌在门户里）时才显示自带导航；嵌在门户中由门户菜单负责。
 * 注意标志在 window.proxy 上（qiankun 的沙箱），直接读 window.__POWERED_BY_QIANKUN__ 是 undefined。
 */
const standalone = !qiankunWindow.__POWERED_BY_QIANKUN__;
const activeTab = ref<string>(String(route.name || "my"));

/** 当前是否在某个页面 */
function isPage(name: string) {
  return activeTab.value === name;
}

function goPage(name: string) {
  if (activeTab.value === name) return;
  activeTab.value = name;
  if (router.currentRoute.value.name !== name) {
    router.push({ name }).catch(() => undefined);
  }
}

/** 跳到 AI 能力平台，并预选 CMDB 能力包（对话统一在平台里做） */
const goPlatform = () => {
  // 必须带结尾斜杠：nginx 的 location 是 /ai-platform/，写成 /ai-platform 会 404
  window.open(window.location.origin + "/ai-platform/?skill=cmdb-resource-query", "_blank");
};
const activeWorkspace = ref<number | undefined>(undefined);
const workspaceList = ref<any[]>([]);

const loading = reactive({ my: false, dept: false, resource: false, topo: false });

// ---------------- 个人大盘 ----------------
const myStat = ref<any>({ items: [] });
const myChartRef = ref<HTMLElement>();
let myChart: any;

// ---------------- 部门大盘 ----------------
const deptTree = ref<any[]>([]);
const flatDepts = ref<any[]>([]);
const deptStat = ref<any>({ items: [], subDepts: [] });
const deptChartRef = ref<HTMLElement>();
let deptChart: any;

// ---------------- 资源查询 ----------------
const ciTypes = ref<any[]>([]);
const resources = ref<any[]>([]);
const resourceTotal = ref(0);
const query = reactive({
  typeCode: undefined as string | undefined,
  deptId: undefined as number | undefined,
  keyword: "",
  pageNo: 1,
  pageSize: 20,
});

// ---------------- 详情 / 拓扑 ----------------
const detailVisible = ref(false);
const detail = ref<any>({});
// 应用拓扑（整个应用一张图，不按单个服务展开）
const apps = ref<any[]>([]);
const topoAppId = ref<number | undefined>(undefined);
const topoHint = ref("");
const appTopoChartRef = ref<HTMLElement>();
let appTopoChart: Meta2d | null = null;
let appTopoReady = false;

const TYPE_COLORS: Record<string, string> = {
  APP: "#5470c6",
  DB: "#91cc75",
  MIDDLE: "#fac858",
  VM: "#73c0de",
  PHYSICAL: "#ee6666",
  LB: "#c58cff",
};
function typeColor(code: string) {
  return TYPE_COLORS[code] || "#999";
}

function flattenDepts(nodes: any[], out: any[] = []) {
  (nodes || []).forEach((n) => {
    out.push(n);
    if (n.child) flattenDepts(n.child, out);
  });
  return out;
}

async function loadMyStat() {
  loading.my = true;
  try {
    const res: any = await statMy();
    myStat.value = res || { items: [] };
    await nextTick();
    renderMyChart();
  } catch (e) {
    console.log(e);
  } finally {
    loading.my = false;
  }
}

function renderMyChart() {
  if (!myChartRef.value) return;
  if (!myChart) myChart = echarts.init(myChartRef.value);
  const items = myStat.value.items || [];
  myChart.setOption({
    tooltip: { trigger: "axis" },
    legend: { data: ["主岗", "备岗"], bottom: 0 },
    grid: { left: 40, right: 20, top: 20, bottom: 40 },
    xAxis: {
      type: "category",
      data: items.map((i: any) => i.typeName),
      axisLabel: { interval: 0, rotate: items.length > 4 ? 20 : 0 },
    },
    yAxis: { type: "value", minInterval: 1 },
    series: [
      {
        name: "主岗",
        type: "bar",
        barWidth: 18,
        itemStyle: { color: "#5470c6", borderRadius: [3, 3, 0, 0] },
        data: items.map((i: any) => i.mainCount),
      },
      {
        name: "备岗",
        type: "bar",
        barWidth: 18,
        itemStyle: { color: "#fac858", borderRadius: [3, 3, 0, 0] },
        data: items.map((i: any) => i.backupCount),
      },
    ],
  });
}

async function loadDeptTree() {
  const res: any = await deptTree();
  deptTree.value = res || [];
  flatDepts.value = flattenDepts(deptTree.value);
}

async function loadDeptStat(deptId?: number) {
  loading.dept = true;
  try {
    const res: any = await statDept(deptId);
    deptStat.value = res || { items: [], subDepts: [] };
    await nextTick();
    renderDeptChart();
  } catch (e) {
    console.log(e);
  } finally {
    loading.dept = false;
  }
}

function renderDeptChart() {
  if (!deptChartRef.value) return;
  if (!deptChart) deptChart = echarts.init(deptChartRef.value);
  const items = deptStat.value.items || [];
  deptChart.setOption({
    tooltip: { trigger: "item" },
    legend: { bottom: 0 },
    series: [
      {
        type: "pie",
        radius: ["42%", "68%"],
        center: ["50%", "45%"],
        avoidLabelOverlap: true,
        label: { formatter: "{b}\n{c}" },
        data: items.map((i: any) => ({
          name: i.typeName,
          value: i.totalCount,
          itemStyle: { color: typeColor(i.typeCode) },
        })),
      },
    ],
  });
}

async function loadResources() {
  loading.resource = true;
  try {
    const res: any = await ciList({
      typeCode: query.typeCode,
      deptId: query.deptId,
      keyword: query.keyword,
      pageNo: query.pageNo,
      pageSize: query.pageSize,
    });
    resources.value = res?.records || [];
    resourceTotal.value = res?.total || 0;
  } catch (e) {
    console.log(e);
  } finally {
    loading.resource = false;
  }
}

function resetQuery() {
  query.typeCode = undefined;
  query.deptId = undefined;
  query.keyword = "";
  query.pageNo = 1;
  loadResources();
}

function onMyRowClick(row: any) {
  query.typeCode = row.typeCode;
  query.pageNo = 1;
  goPage("resource");
  loadResources();
}

function onDeptClick(node: any) {
  loadDeptStat(node.deptId);
}

async function onResourceClick(row: any) {
  const res: any = await ciDetail(row.ci_id);
  detail.value = res || {};
  detailVisible.value = true;
}

/** 应用清单（拓扑的入口） */
async function loadApps() {
  const res: any = await appList();
  apps.value = res?.records || [];
  if (!topoAppId.value && apps.value.length) {
    topoAppId.value = apps.value[0].ci_id;
  }
  return apps.value;
}

/** 拉整个应用的拓扑 */
async function loadAppTopo() {
  if (!topoAppId.value) {
    topoHint.value = "请先选择应用";
    return;
  }
  loading.topo = true;
  try {
    const res: any = await appTopo(topoAppId.value);
    const nodes = res?.nodes || [];
    const edges = res?.edges || [];
    topoHint.value = `${nodes.length} 个资源 · ${edges.length} 条关系`;
    await nextTick();
    renderAppTopo(nodes, edges);
  } catch (e) {
    topoHint.value = "拓扑加载失败";
  } finally {
    loading.topo = false;
  }
}

/**
 * 分层渲染：应用在最左，往右依次是 数据库/中间件/负载均衡 → 虚拟机 → 物理机。
 * 用 meta2d 画（固定坐标，不用力导向，视觉上稳定好看）。
 */
async function renderAppTopo(nodes: any[], edges: any[]) {
  const container = appTopoChartRef.value;
  if (!container) return;
  const m2d = await ensureMeta2d(container);
  m2d.open(buildTopoData(nodes, edges, container));
  // open 是分批加载的，等全部图元进场再缩放，否则会漏画 + 视口没对齐
  await m2d.whenLoaded();
  // 主题要在 open 之后再切：open 会按 data 重置画布背景
  m2d.setTheme("light");
}

/** 组装 meta2d 图纸：节点是矩形，连线是带箭头的折线。 */
function buildTopoData(nodes: any[], edges: any[], container?: HTMLElement) {
  const LAYER_W = 250;
  const NODE_W = 170;
  const NODE_H = 56;
  const ROW_H = 92;

  const layers = new Map<number, any[]>();
  for (const n of nodes) {
    const d = Number(n.depth ?? 0);
    if (!layers.has(d)) layers.set(d, []);
    layers.get(d)!.push(n);
  }
  const layerKeys = [...layers.keys()].sort((a, b) => a - b);

  const pos = new Map<number, { x: number; y: number }>();
  const pens: any[] = [];
  // 每列的高度先算出来，列内按列高垂直居中。
  // 注意：坐标必须全部 >= 0 —— meta2d 的视口以 (0,0) 为原点，
  // 负坐标的图元会被视口裁掉（表现为「节点不画、连线还在」）。
  const MARGIN = 40;
  const colHeights = layerKeys.map((depth) => {
    const n = layers.get(depth)!.length;
    return (n - 1) * ROW_H + NODE_H;
  });
  const maxHeight = Math.max(...colHeights, 0);
  layerKeys.forEach((depth, col) => {
    const colNodes = layers.get(depth)!;
    const top = MARGIN + (maxHeight - colHeights[col]) / 2;
    colNodes.forEach((n, row) => {
      const x = col * LAYER_W + MARGIN;
      const y = top + row * ROW_H;
      pos.set(n.ci_id, { x, y });
      pens.push({
        id: `n${n.ci_id}`,
        category: 0, // PenCategory.Node
        type: "rectangle",
        x,
        y,
        width: NODE_W,
        height: NODE_H,
        text: n.ci_name,
        background: typeColor(n.type_code),
        color: "#ffffff",
        fontSize: 13,
        stroke: "#ffffff",
        strokeWidth: 1,
        borderRadius: 8,
        textAlign: "center",
      });
    });
  });

  edges.forEach((e: any, i: number) => {
    const a = pos.get(e.from);
    const b = pos.get(e.to);
    if (!a || !b) return;
    const x1 = a.x + NODE_W;
    const y1 = a.y + NODE_H / 2;
    const x2 = b.x;
    const y2 = b.y + NODE_H / 2;
    pens.push({
      id: `l${i}`,
      category: 1, // PenCategory.Line
      type: "line",
      x: Math.min(x1, x2),
      y: Math.min(y1, y2),
      width: Math.abs(x2 - x1),
      height: Math.abs(y2 - y1),
      anchors: [
        { x: x1, y: y1 },
        { x: x2, y: y2 },
      ],
      text: e.rel_name || "",
      fontSize: 11,
      color: "#8a99ad",
      stroke: "#b6c2d1",
      lineWidth: 1.4,
      toArrow: "triangle",
      toArrowSize: 8,
    });
  });

  // 自己算视口：fitView 在图元分批进场时容易算错（画布边缘的节点会被切掉）。
  // meta2d 的坐标换算：屏幕坐标 = 逻辑坐标 * scale + x/y
  const cols = layerKeys.length;
  const contentW = (cols - 1) * LAYER_W + NODE_W + MARGIN * 2;
  const contentH = maxHeight + MARGIN * 2;
  const cw = container?.clientWidth || 1200;
  const ch = container?.clientHeight || 560;
  const scale = Math.max(0.2, Math.min(cw / contentW, ch / contentH, 1.1));
  const viewX = (cw - contentW * scale) / 2 - MARGIN * scale;
  const viewY = (ch - contentH * scale) / 2 - MARGIN * scale;

  return { pens, background: "#fbfcfe", x: viewX, y: viewY, scale };
}

/** 创建 meta2d 实例（自定义元素只注册一次） */
async function ensureMeta2d(container: HTMLElement): Promise<Meta2d> {
  if (appTopoChart && appTopoReady) return appTopoChart;
  try {
    createMeta2d();
  } catch (e) {
    /* 自定义元素已注册 */
  }
  container.innerHTML = "<le5le-meta2d></le5le-meta2d>";
  const el = container.querySelector("le5le-meta2d") as Meta2d;
  appTopoChart = el;
  await el.ready;
  el.setMode(Mode.Edit);
  // 浅色主题：内置的 light 主题要先注册再切，否则会回退到 dark
  el.registerTheme("light", {
    color: "#222222",
    background: "#ffffff",
    parentBackground: "#f0f1f2",
    ruleColor: "#c8d0e1",
    ruleOptions: { background: "#f7f8fa", textColor: "#c8d0e1" },
  } as any);
  el.setTheme("light");
  appTopoReady = true;
  return el;
}

async function onPageChange(name: string) {
  if (name === "my") loadMyStat();
  if (name === "dept") {
    if (!deptTree.value.length) await loadDeptTree();
    loadDeptStat();
  }
  if (name === "resource") loadResources();
  if (name === "topo") {
    if (!apps.value.length) await loadApps();
    await loadAppTopo();
  }
}

/** 路由变化 → 切页 + 懒加载 */
watch(
  () => route.name,
  async (name) => {
    activeTab.value = String(name || "my");
    await onPageChange(activeTab.value);
  }
);

async function reloadAll() {
  // 单个接口失败（比如「我的统计」需要登录）不能拖垮整页
  await Promise.all([
    loadMyStat().catch(() => undefined),
    loadDeptTree().catch(() => undefined),
    loadDeptStat().catch(() => undefined),
    loadResources().catch(() => undefined),
  ]);
}

function onResize() {
  myChart?.resize();
  deptChart?.resize();
}

onMounted(async () => {
  window.addEventListener("resize", onResize);
  try {
    const res: any = await ciTypes();
    ciTypes.value = res || [];
  } catch (e) {
    console.log(e);
  }
  await reloadAll();
  // 首屏按路由加载对应页面
  await onPageChange(activeTab.value);
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", onResize);
  myChart?.dispose();
  deptChart?.dispose();
});
</script>

<style scoped lang="scss">
/* 统一侧边栏布局：左导航 + 右内容（与 AI 能力平台一致，便于后续扩页面） */
.cmdb-layout {
  display: flex;
  align-items: stretch;
  height: 100%;
  min-height: 0;
}

.cmdb-side {
  width: 168px;
  flex: 0 0 168px;
  background: #fff;
  border-right: 1px solid #e6ebf2;
  padding: 12px 8px;
  overflow-y: auto;
}

.cmdb-side-title {
  font-size: 12px;
  color: #98a4b3;
  padding: 4px 10px 10px;
}

.cmdb-side-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 10px;
  margin-bottom: 4px;
  border-radius: 8px;
  color: #4b5563;
  font-size: 13px;
  text-decoration: none;
  transition: background 0.15s, color 0.15s;
}

.cmdb-side-item:hover {
  background: #f2f5f9;
  color: #1f2937;
}

.cmdb-side-item.active {
  background: #eaf1ff;
  color: #2f6bff;
  font-weight: 600;
}

.cmdb-main {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
  padding-right: 4px;
}

.cmdb-section {
  display: block;
}

.cmdb-page {
  padding: 16px 20px;
  height: 100%;
  overflow: auto;
  background: #f5f7fa;

  .page-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;

    .title {
      display: flex;
      align-items: baseline;
      gap: 12px;

      .title-text {
        font-size: 20px;
        font-weight: 600;
        color: #262626;
      }

      .title-sub {
        font-size: 13px;
        color: #8c8c8c;
      }
    }

    .ws-select {
      width: 160px;
    }
  }

  .pane {
    min-height: 420px;
  }

  .mt16 {
    margin-top: 16px;
  }

  .stat-card {
    background: #fff;
    border-radius: 4px;
    padding: 18px 20px;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
    height: 100%;

    .stat-label {
      font-size: 13px;
      color: #8c8c8c;
    }

    .stat-value {
      font-size: 32px;
      font-weight: 600;
      color: #262626;
      line-height: 1.4;

      &.small {
        font-size: 22px;
      }
    }

    .stat-tip {
      font-size: 12px;
      color: #bfbfbf;
    }

    &.main .stat-value {
      color: #5470c6;
    }

    &.backup .stat-value {
      color: #faad14;
    }
  }

  .panel {
    background: #fff;
    border-radius: 4px;
    padding: 16px;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
    height: 100%;

    .panel-title {
      font-size: 14px;
      font-weight: 600;
      color: #262626;
      margin-bottom: 12px;
    }
  }

  .dept-tree-panel {
    max-height: 460px;
    overflow: auto;
  }

  .chart {
    height: 300px;
  }

  .topo-chart {
    height: 520px;
  }

  .app-topo-chart {
    height: 560px;
    width: 100%;
    background: #fbfcfe;
    border: 1px solid #e6ebf2;
    border-radius: 8px;
  }

  .topo-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    justify-content: center;
    padding-top: 8px;

    .legend-item {
      font-size: 12px;
      color: #595959;
      display: inline-flex;
      align-items: center;
      gap: 4px;

      .dot {
        width: 10px;
        height: 10px;
        border-radius: 2px;
        display: inline-block;
      }
    }
  }

  .num {
    font-weight: 600;
    &.main {
      color: #5470c6;
    }
    &.backup {
      color: #faad14;
    }
  }

  .filter-bar {
    display: flex;
    gap: 12px;
    align-items: center;
    margin-bottom: 12px;

    .w180 {
      width: 180px;
    }
    .w240 {
      width: 240px;
    }

    .total-hint {
      font-size: 12px;
      color: #8c8c8c;
      margin-left: auto;
    }
  }

  .pagination {
    margin-top: 12px;
    display: flex;
    justify-content: flex-end;
  }

  .tree-node {
    .tree-count {
      font-style: normal;
      color: #bfbfbf;
      font-size: 12px;
      margin-left: 6px;
    }
  }

  .attr-json {
    margin: 0;
    font-size: 12px;
    white-space: pre-wrap;
    word-break: break-all;
  }
}
</style>
