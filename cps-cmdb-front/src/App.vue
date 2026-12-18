<template>
  <div class="cmdb-page">
    <div class="page-header">
      <div class="title">
        <span class="title-text">CMDB 智能查询</span>
        <span class="title-sub">资源查询 · 拓扑下钻 · 个人/部门统计</span>
      </div>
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
          v-for="it in visiblePages"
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
                  :data="deptTreeData"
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
        <div v-loading="loading.resource" class="pane solid">
          <div class="filter-bar">
            <el-select v-model="query.typeCode" placeholder="资源类型" clearable class="w180">
              <el-option
                v-for="t in ciTypesData"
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
            <el-button v-if="can('GET', '/api/cmdb/ci')" type="primary" @click="loadResources">查询</el-button>
            <el-button v-if="can('GET', '/api/cmdb/ci')" @click="resetQuery">重置</el-button>
            <el-tooltip v-else content="没有该接口的权限" placement="top">
              <el-button type="primary" disabled>查询</el-button>
            </el-tooltip>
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
                <el-tag :type="statusTagType(row.status)" size="small" effect="light">
                  {{ statusText(row.status) }}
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
        <div class="pane solid">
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
            <el-button v-if="can('GET', '/api/cmdb/topo')" @click="loadAppTopo">刷新</el-button>
            <el-tooltip v-else content="没有该接口的权限" placement="top">
              <el-button disabled>刷新</el-button>
            </el-tooltip>
            <span class="total-hint">{{ topoHint }}</span>
          </div>

          <div v-loading="loading.topo" ref="appTopoChartRef" class="app-topo-chart"></div>

          <div class="topo-legend">
            <span v-for="t in ciTypesData" :key="t.type_code" class="legend-item">
              <img
                class="legend-icon"
                :src="iconDataUrl(t.type_code, typeColor(t.type_code))"
                :alt="t.type_name"
              />{{ t.type_name }}
            </span>
          </div>
        </div>
      </section>
      </main>
    </div>

    <!-- ============ 资源详情 ============ -->
    <el-drawer v-model="detailVisible" size="640px" class="cmdb-drawer">
      <!-- 头部：类型图标 + 名称 + 状态标签（原来看不到资源类型，一眼看不出是什么） -->
      <template #header>
        <div class="detail-head">
          <span class="detail-head-icon">
            <img :src="iconDataUrl(detail.type_code, typeColor(detail.type_code))" :alt="detail.type_name" />
          </span>
          <span class="detail-head-name">{{ detail.ci_name || '资源详情' }}</span>
          <el-tag :type="statusTagType(detail.status)" size="small" effect="light">
            {{ statusText(detail.status) }}
          </el-tag>
        </div>
      </template>

      <div class="detail-meta">
        <span class="detail-meta-type">{{ detail.type_name || '-' }}</span>
        <span class="detail-meta-code">{{ detail.ci_code || '-' }}</span>
      </div>

      <el-descriptions :column="2" border size="small" class="detail-desc">
        <el-descriptions-item label="编码">{{ detail.ci_code || '-' }}</el-descriptions-item>
        <el-descriptions-item label="类型">{{ detail.type_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusTagType(detail.status)" size="small" effect="light">
            {{ statusText(detail.status) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="IP">{{ detail.ip || '-' }}</el-descriptions-item>
        <el-descriptions-item label="主岗">{{ detail.maintainer_a || '-' }}</el-descriptions-item>
        <el-descriptions-item label="备岗">{{ detail.maintainer_b || '-' }}</el-descriptions-item>
        <el-descriptions-item label="部门" :span="2">{{ detail.path_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="项目" :span="2">{{ detail.project_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="扩展属性" :span="2">
          <pre class="attr-json">{{ JSON.stringify(detail.attr_data || {}, null, 2) }}</pre>
        </el-descriptions-item>
      </el-descriptions>

      <div class="panel mt16 detail-rel">
        <div class="panel-title">关联资源</div>
        <el-table :data="detail.relations || []" size="small" :show-header="(detail.relations || []).length > 0">
          <el-table-column prop="rel_name" label="关系" width="130" />
          <el-table-column prop="to_ci_name" label="目标资源" show-overflow-tooltip />
          <el-table-column prop="to_type_name" label="类型" width="100" />
          <el-table-column prop="to_maintainer_a" label="主岗" width="110" />
        </el-table>
      </div>
    </el-drawer>

  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch, nextTick } from "vue";
import { useRoute, useRouter } from "vue-router";
import { qiankunWindow } from "vite-plugin-qiankun/dist/helper";
import { OfficeBuilding, Search, Share, User } from "@element-plus/icons-vue";
import * as echarts from "echarts";
import { iconDataUrl, nodeCardDataUrl, NODE_W, NODE_H } from "./icons";
import {
  // 注意：这里给 API 函数起别名，避免和下面的本地 ref 同名（同名会互相遮蔽）
  ciTypes as ciTypesApi, deptTree as deptTreeApi,
  ciList, ciDetail, ciRelations, appTopo, appList,
  statMy, statDept, search,
} from "./api";
import { ElMessage } from "element-plus";
import { hasApiPerm, loadApiPerms, type ApiPerm } from "./apiPerm";

// 支持用 ?tab=topo 直接打开「应用拓扑」（方便收藏/外链）
/** 左侧导航（后续扩页面只改这里） */
const PAGES = [
  { name: "my", label: "个人资源统计", icon: User, requires: ["GET", "/api/cmdb/stat/my"] },
  { name: "dept", label: "部门资源统计", icon: OfficeBuilding, requires: ["GET", "/api/cmdb/stat/dept"] },
  { name: "resource", label: "资源查询", icon: Search, requires: ["GET", "/api/cmdb/ci"] },
  { name: "topo", label: "应用拓扑", icon: Share, requires: ["GET", "/api/cmdb/topo"] },
];

/**
 * 当前用户的接口权限（按钮权限）。
 *
 * 来自宿主的 localStorage.userinfo.menus 里每个菜单节点上的 resources
 * （auth-all 的 sys_menu_resource）。角色→菜单→按钮 同一条链路，
 * 所以和后端的接口级拦截用的是**同一份数据**：
 * 看不到的页面，后端也会 403 —— 不会出现「菜单能点、接口报错」。
 *
 * 独立运行（没有宿主登录态）时权限集合为空 → 不做过滤（保持能调试）。
 */
const apiPerms = ref<ApiPerm[]>([]);
const hasPerm = (method: string, path: string) => hasApiPerm(apiPerms.value, method, path);
/** 有宿主登录态时才按权限过滤；独立跑时全部显示 */
const permissionLoaded = ref(false);
/**
 * 按钮级权限判断。
 *
 * 语义与后端一致：**只有"纳管"的接口才拦，没纳管的放行**
 * （后端：路径在 auth_menu_resource 里有规则才强制校验）。
 * 这样没配权限点的老功能不会因为这次改造突然消失。
 */
const can = (method: string, path: string) => hasApiPerm(apiPerms.value, method, path);

const visiblePages = computed(() =>
  permissionLoaded.value
    ? PAGES.filter((pg) => hasPerm(pg.requires[0], pg.requires[1]))
    : PAGES
);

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
/**
 * 工作空间：以前页头右边有个「选择空间」下拉，但它**从来没被赋值过**
 * （workspaceList 一直是空数组 → 下拉里一条选项都没有 → 是个纯摆设）。
 * 真正的工作空间来自宿主的登录态：api.ts 读 localStorage.userinfo 的
 * workspace_id，塞进 Workspace-Id 请求头。所以这里直接去掉了。
 */
const loading = reactive({ my: false, dept: false, resource: false, topo: false });

// ---------------- 个人大盘 ----------------
const myStat = ref<any>({ items: [] });
const myChartRef = ref<HTMLElement>();
let myChart: any;

// ---------------- 部门大盘 ----------------
const deptTreeData = ref<any[]>([]);
const flatDepts = ref<any[]>([]);
const deptStat = ref<any>({ items: [], subDepts: [] });
const deptChartRef = ref<HTMLElement>();
let deptChart: any;

// ---------------- 资源查询 ----------------
const ciTypesData = ref<any[]>([]);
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
/** 应用拓扑图（ECharts graph 实例） */
let topoChart: any = null;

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

/** 状态文案（库里存的是 online/offline，界面上要中文） */
function statusText(s?: string): string {
  if (!s) return "-";
  if (s === "online") return "在线";
  if (s === "offline") return "离线";
  return s;
}

/** 状态标签配色 */
function statusTagType(s?: string): "success" | "info" | "warning" {
  if (s === "online") return "success";
  if (s === "offline") return "info";
  return "warning";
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
  const res: any = await deptTreeApi();
  deptTreeData.value = res || [];
  flatDepts.value = flattenDepts(deptTreeData.value);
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
 *
 * 用 **ECharts graph** 画（固定坐标，不用力导向，视觉上稳定）：
 * - 节点 = 一张 SVG 卡片（白底圆角 + 类型色图标 + 名称 + 类型名），
 *   整张当 symbol 画 → 图标和文字排版完全可控，比「矩形 + 居中白字」清楚得多；
 * - 每种资源类型一套图标，光靠颜色分不出来的时候还能靠形状；
 * - 悬停出详情 tooltip，点节点直接开资源详情抽屉。
 */
async function renderAppTopo(nodes: any[], edges: any[]) {
  const container = appTopoChartRef.value;
  if (!container) return;
  const layout = buildTopoLayout(nodes);
  if (!topoChart) {
    topoChart = echarts.init(container, undefined, { renderer: "canvas" });
    topoChart.on("click", (p: any) => {
      if (p?.dataType === "node" && p?.data?.ci_id) {
        onResourceClick({ ci_id: p.data.ci_id });
      }
    });
  }
  topoChart.setOption(buildTopoOption(layout, edges), true);
  topoChart.resize();
}

/** 按 depth 分层算坐标（应用在最左，逐层向右） */
function buildTopoLayout(nodes: any[]) {
  const LAYER_W = 232;
  const ROW_H = 96;
  const MARGIN = 24;

  const layers = new Map<number, any[]>();
  for (const n of nodes) {
    const d = Number(n.depth ?? 0);
    if (!layers.has(d)) layers.set(d, []);
    layers.get(d)!.push(n);
  }
  const layerKeys = [...layers.keys()].sort((a, b) => a - b);

  // 每列高度先算出来，列内垂直居中
  const colHeights = layerKeys.map((depth) => {
    const n = layers.get(depth)!.length;
    return (n - 1) * ROW_H + NODE_H;
  });
  const maxHeight = Math.max(...colHeights, 0);

  const pos = new Map<number, { x: number; y: number }>();
  layerKeys.forEach((depth, col) => {
    const colNodes = layers.get(depth)!;
    const top = MARGIN + (maxHeight - colHeights[col]) / 2;
    colNodes.forEach((n, row) => {
      pos.set(n.ci_id, { x: col * LAYER_W + MARGIN, y: top + row * ROW_H });
    });
  });

  return { nodes, layerKeys, pos, maxHeight, MARGIN };
}

/** 组装 ECharts graph 配置 */
function buildTopoOption(layout: any, edges: any[]) {
  const { nodes, pos } = layout;

  const data = nodes.map((n: any) => {
    const color = typeColor(n.type_code);
    const p = pos.get(n.ci_id) || { x: 0, y: 0 };
    return {
      id: String(n.ci_id),
      name: n.ci_name,
      ci_id: n.ci_id,
      type_code: n.type_code,
      type_name: n.type_name || "",
      status: n.status || "",
      ip: n.ip || "",
      maintainer: n.maintainer_a || "",
      x: p.x + NODE_W / 2,
      y: p.y + NODE_H / 2,
      symbol: "image://" + nodeCardDataUrl({
        name: n.ci_name || "",
        typeName: n.type_name || "",
        typeCode: n.type_code,
        color,
      }),
      symbolSize: [NODE_W, NODE_H],
      symbolOffset: [0, 0],
    };
  });

  const links = edges
    .map((e: any, i: number) => {
      const a = pos.get(e.from);
      const b = pos.get(e.to);
      if (!a || !b) return null;
      return {
        id: `l${i}`,
        source: String(e.from),
        target: String(e.to),
        rel_name: e.rel_name || "",
      };
    })
    .filter(Boolean);

  return {
    backgroundColor: "transparent",
    animation: true,
    animationDuration: 420,
    animationEasingUpdate: "quinticInOut",
    tooltip: {
      trigger: "item",
      backgroundColor: "rgba(28,36,50,0.92)",
      borderWidth: 0,
      padding: [8, 12],
      textStyle: { color: "#fff", fontSize: 12 },
      formatter: (p: any) => {
        if (p.dataType === "edge") {
          return `${p.data.rel_name || "关联"}`;
        }
        const d = p.data || {};
        const rows = [
          `<div style="font-weight:600;margin-bottom:4px">${d.name || ""}</div>`,
          `<div style="opacity:.75">类型：${d.type_name || "-"}</div>`,
        ];
        if (d.ip) rows.push(`<div style="opacity:.75">IP：${d.ip}</div>`);
        if (d.status) rows.push(`<div style="opacity:.75">状态：${d.status}</div>`);
        if (d.maintainer) rows.push(`<div style="opacity:.75">主岗：${d.maintainer}</div>`);
        return rows.join("");
      },
    },
    series: [
      {
        type: "graph",
        layout: "none",
        roam: true,
        // 连线画在节点下面
        z: 1,
        data,
        links,
        edgeSymbol: ["none", "arrow"],
        edgeSymbolSize: 8,
        lineStyle: {
          color: "#c2cede",
          width: 1.4,
          curveness: 0.08,
          opacity: 0.9,
        },
        edgeLabel: {
          show: true,
          formatter: (p: any) => p.data?.rel_name || "",
          fontSize: 11,
          color: "#8a99ad",
          backgroundColor: "rgba(251,252,254,0.85)",
          padding: [2, 4],
          borderRadius: 3,
        },
        emphasis: {
          focus: "adjacency",
          lineStyle: { width: 2, color: "#8fb0e8" },
          edgeLabel: { show: true, color: "#4b6ea8" },
        },
        blur: {
          itemStyle: { opacity: 0.35 },
          lineStyle: { opacity: 0.15 },
          edgeLabel: { opacity: 0 },
        },
        label: { show: false },
        lineStyle_extra: undefined,
      },
    ],
  };
}

async function onPageChange(name: string) {
  if (name === "my") loadMyStat();
  if (name === "dept") {
    if (!deptTreeData.value.length) await loadDeptTree();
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
  topoChart?.resize();
}

onMounted(async () => {
  // 加载接口权限（宿主登录态里的 menus）
  apiPerms.value = loadApiPerms();
  permissionLoaded.value = apiPerms.value.length > 0;
  window.addEventListener("resize", onResize);
  try {
    const res: any = await ciTypesApi();
    ciTypesData.value = res || [];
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
  topoChart?.dispose();
  topoChart = null;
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
  /* 画布：和 AI 能力平台同一个色，两个子应用看起来是一套 */
  background: #f2f5fa;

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

  /* 直接铺内容的页面（资源查询 / 应用拓扑）：给一张白卡片，
     和另外两页的 .panel 是同一套视觉语言 */
  .pane.solid {
    background: #fff;
    border: 1px solid #e3e9f2;
    border-radius: 12px;
    padding: 16px;
    box-shadow: 0 1px 2px rgba(24, 25, 28, 0.04), 0 12px 32px -24px rgba(24, 25, 28, 0.22);
  }

  .pane.solid .app-topo-chart {
    border: none;
    border-radius: 10px;
  }

  .mt16 {
    margin-top: 16px;
  }

  .stat-card {
    background: #fff;
    border: 1px solid #e3e9f2;
    border-radius: 12px;
    padding: 18px 20px;
    box-shadow: 0 1px 2px rgba(24, 25, 28, 0.04), 0 12px 32px -24px rgba(24, 25, 28, 0.22);
    /* 原来写 height:100% 想让四张卡等高，但百分比高度在「父高不确定」时
       会把卡片撑出一截空白，底部还跟下一行贴太近。
       四张卡内容结构一样，去掉后自然等高。 */
    transition: box-shadow 0.18s, transform 0.18s;

    &:hover {
      box-shadow: 0 2px 4px rgba(24, 25, 28, 0.05), 0 16px 36px -24px rgba(24, 25, 28, 0.28);
    }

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
    border: 1px solid #e3e9f2;
    border-radius: 12px;
    padding: 16px;
    box-shadow: 0 1px 2px rgba(24, 25, 28, 0.04), 0 12px 32px -24px rgba(24, 25, 28, 0.22);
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
    border: 1px solid #e3e9f2;
    border-radius: 12px;
    overflow: hidden;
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

      .legend-icon {
        width: 16px;
        height: 16px;
        display: inline-block;
        flex: 0 0 auto;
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
    /* 拓扑页的「选择应用」用的是 w260，之前漏了这条规则，
       el-select 拿不到宽度 → 宽度塌成内容宽，看起来就是「样式有问题」。 */
    .w260 {
      width: 260px;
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

  /* 表格：表头浅灰、行分隔线淡一点，跟卡片是一套 */
  .el-table {
    --el-table-border-color: #edf1f7;
    --el-table-header-bg-color: #f7f9fc;
    --el-table-header-text-color: #5b6472;
    --el-table-row-hover-bg-color: #f5f8fd;
    border-radius: 10px;
    overflow: hidden;
  }

  /* ---------- 资源详情抽屉 ---------- */
  .detail-head {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;

    .detail-head-icon {
      width: 30px;
      height: 30px;
      border-radius: 8px;
      background: #f2f5fa;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex: 0 0 auto;

      img {
        width: 18px;
        height: 18px;
      }
    }

    .detail-head-name {
      font-size: 16px;
      font-weight: 600;
      color: #262626;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  }

  .detail-meta {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: -4px 0 14px;

    .detail-meta-type {
      font-size: 12px;
      color: #5b6472;
      background: #f2f5fa;
      border-radius: 6px;
      padding: 2px 8px;
    }

    .detail-meta-code {
      font-size: 12px;
      color: #98a4b3;
      font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
    }
  }

  .detail-desc {
    border-radius: 10px;
    overflow: hidden;
  }

  .detail-rel {
    height: auto;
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
    max-height: 220px;
    overflow: auto;
    padding: 10px 12px;
    font-size: 12px;
    line-height: 1.6;
    white-space: pre-wrap;
    word-break: break-all;
    background: #f7f9fc;
    border: 1px solid #edf1f7;
    border-radius: 8px;
    font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
    color: #41454b;
  }
}
</style>
