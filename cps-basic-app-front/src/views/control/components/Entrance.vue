<template>
  <div class="control-card service-portal-card" id="entrance-card">
    <div class="card-header">
      <span class="card-header-title">
        <span>服务入口</span>
        <el-tooltip
          content="与个人运营总览同级展示，便于后续微服务独立接入与下线。"
          placement="right"
        >
          <span class="tooltip-icon">
            <FontIcon icon="icon-yiwen" />
          </span>
        </el-tooltip>
      </span>
      <div class="handle">
        <el-tooltip
          content="按住拖拽可移动"
          placement="top"
          :disabled="isDragging"
        >
          <span>
            <FontIcon icon="icon-tuozhuai" />
          </span>
        </el-tooltip>
      </div>
    </div>

    <div class="card-content">
      <div class="portal-grid">
        <button
          v-for="service in pagedServices"
          :key="service.title"
          class="portal-card"
          type="button"
          @click="openService(service)"
        >
          <div class="portal-top">
            <span class="portal-badge">{{ service.badge }}</span>
            <span class="portal-state">{{ service.state }}</span>
          </div>
          <div class="portal-title">{{ service.title }}</div>
          <div class="portal-subtitle">{{ service.subtitle }}</div>
          <div class="portal-desc">{{ service.desc }}</div>
          <div class="portal-bottom">
            <span class="portal-action">{{ service.actionLabel }}</span>
            <span class="portal-hint">{{ service.hint }}</span>
          </div>
        </button>
      </div>

      <div class="pager-bar">
        <div class="pager-meta">
          <span class="pager-title">服务分页</span>
          <span>{{ servicePage }} / {{ servicePageCount }}</span>
        </div>
        <div class="pager-actions">
          <button
            class="pager-btn"
            type="button"
            :disabled="servicePage === 1"
            @click="servicePage -= 1"
          >
            上一页
          </button>
          <button
            class="pager-btn primary"
            type="button"
            :disabled="servicePage === servicePageCount"
            @click="servicePage += 1"
          >
            下一页
          </button>
        </div>
      </div>
    </div>

    <div class="card-cover"></div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { ElMessage } from "element-plus";
import { useRouter } from "vue-router";
import { useUserStore } from "@/stores/modules/user";

defineProps(["isDragging"]);

type ServiceCard = {
  title: string;
  subtitle: string;
  badge: string;
  state: string;
  desc: string;
  hint: string;
  actionLabel: string;
  route?: string;
  /** 仅管理员可见（按「菜单里有没有这个入口」判定） */
  adminOnly?: boolean;
  /**
   * 进入这个入口**需要的接口权限**（method + path）。
   * 没有这些权限的用户看不到这个卡片 —— 与后端的接口级拦截同一份数据
   * （auth-all 的 sys_menu_resource），不会出现「看得见但一点就 403」。
   */
  requires?: { method: string; path: string }[];
};

const router = useRouter();
const userStore = useUserStore();

/**
 * 管理员可见的服务入口。
 *
 * 判定用「菜单里有没有这个入口」而不是「角色名等于超管」——
 * 菜单本身就是 RBAC 的产物：AI 能力管理台（/ai-admin）只授给了超管，
 * 拿不到菜单的人自然看不到这个卡片，口径跟左侧菜单完全一致。
 */
const isAdmin = computed(() =>
  // 能力管理台的入口现在是 AI 能力平台的治理页
  (userStore.menuList || []).some(
    (path: string) => path === "/ai-platform/grant" || path === "/ai-admin"
  )
);

// 首页只保留**已上线**的入口；AI 人效 / 智能助手 / 工单运营 / Zabbix 等
// 暂时下线，后续规划到位再放回来。
const services: ServiceCard[] = [
  {
    title: "CMDB 智能查询",
    subtitle: "资源查询 / 拓扑 / 统计",
    badge: "CMDB",
    state: "已上线",
    desc: "个人与部门资源大盘、资源检索与拓扑下钻，以及基于 AgentScope 的对话式查询。",
    hint: "独立前后端子应用。",
    actionLabel: "进入应用",
    route: "/cmdb",
    // 进入 CMDB 至少要能查资源列表和看个人统计
    requires: [
      { method: "GET", path: "/api/cmdb/ci" },
      { method: "GET", path: "/api/cmdb/stat/my" },
    ],
  },
  {
    title: "AI 能力管理台",
    subtitle: "技能 / MCP / 插件 / 授权",
    badge: "AI Admin",
    state: "已上线",
    desc: "定义与治理 AgentScope 的技能、MCP Server、插件，按部门与角色授权下放。",
    hint: "与智能底座同体（AI 能力平台的治理页）。",
    actionLabel: "进入应用",
    route: "/ai-platform/grant",
    adminOnly: true,
  },
  {
    title: "AI 待办看板",
    subtitle: "编辑 / 删除 / 状态 / 日期",
    badge: "Todo",
    state: "规划中",
    desc: "作为独立微服务子项目，支持个人手工维护与 AI 自动建议。",
    hint: "聊天与工单联动。",
    actionLabel: "查看规划",
  },
];

const servicePage = ref(1);
const servicePageSize = 6;
const servicePageCount = computed(() =>
  Math.max(1, Math.ceil(visibleServices.value.length / servicePageSize))
);
const visibleServices = computed(() =>
  services.filter((s) => {
    if (s.adminOnly && !isAdmin.value) return false;
    // 接口权限：全部要求都满足才显示
    if (s.requires && s.requires.length) {
      return s.requires.every((r) => userStore.hasApiPerm(r.method, r.path));
    }
    return true;
  })
);

const pagedServices = computed(() => {
  const start = (servicePage.value - 1) * servicePageSize;
  return visibleServices.value.slice(start, start + servicePageSize);
});

const showComingSoon = (entry: string) => {
  ElMessage.info(`${entry} 接口和接入方案仍在建设中`);
};

const openService = (service: ServiceCard) => {
  // 没有落地页的（如 agent 运行时底座）不跳，避免拼出 undefined 路径
  if (service.route) {
    router.push({ path: service.route }).catch(() => undefined);
    return;
  }
  showComingSoon(service.title);
};
</script>

<style scoped lang="scss">
.service-portal-card {
  min-height: 460px;
}

.card-content {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.portal-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.portal-card {
  min-height: 168px;
  padding: 14px;
  border: 1px solid #e5ebf5;
  border-radius: 16px;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(247, 250, 255, 0.98) 100%);
  text-align: left;
  cursor: pointer;
  transition:
    transform 0.18s ease,
    border-color 0.18s ease,
    box-shadow 0.18s ease;

  &:hover {
    transform: translateY(-2px);
    border-color: #cddcf7;
    box-shadow: 0 12px 22px rgba(34, 76, 145, 0.08);
  }
}

.portal-top,
.portal-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.portal-badge,
.portal-state {
  border-radius: 999px;
  padding: 4px 9px;
  font-size: 11px;
  line-height: 1;
}

.portal-badge {
  background: #eef4ff;
  color: #2a5fd6;
}

.portal-state {
  background: #eff7f1;
  color: #2d7f48;
}

.portal-title {
  margin-top: 14px;
  font-size: 15px;
  line-height: 1.35;
  font-weight: 600;
  color: #182335;
}

.portal-subtitle {
  margin-top: 6px;
  color: #5f6d81;
  font-size: 12px;
}

.portal-desc {
  margin-top: 10px;
  min-height: 54px;
  color: #6b7788;
  font-size: 12px;
  line-height: 1.7;
}

.portal-action {
  color: #1f69ff;
  font-size: 12px;
  font-weight: 600;
}

.portal-hint {
  color: #7d8798;
  font-size: 11px;
}

.pager-bar {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 14px;
  margin-top: 4px;
}

.pager-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #5e6c80;
  font-size: 12px;
}

.pager-title {
  color: #8692a4;
}

.pager-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.pager-btn {
  min-width: 72px;
  padding: 7px 14px;
  border-radius: 999px;
  border: 1px solid #d6deec;
  background: #fff;
  color: #304053;
  cursor: pointer;
  font-size: 12px;

  &.primary {
    border-color: #d8e5ff;
    background: #eef4ff;
    color: #2159cf;
  }

  &:disabled {
    cursor: not-allowed;
    color: #9aa7b8;
    background: #f5f7fb;
    border-color: #e2e8f2;
  }
}

.tooltip-icon {
  display: inline-flex;
  align-items: center;
  margin-left: 8px;
  color: #8a95a7;
  cursor: pointer;
}

@media (max-width: 1200px) {
  .portal-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .portal-grid {
    grid-template-columns: 1fr;
  }

  .pager-bar {
    align-items: stretch;
    flex-direction: column;
  }

  .pager-actions {
    justify-content: flex-end;
  }
}
</style>
