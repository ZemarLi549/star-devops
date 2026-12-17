import { MODULE_ID } from "@/globals/constant";

export const menuTitleMap = [
  {
    title: '服务中心',
    key: 'business-observe',
    moduleId: MODULE_ID.BUSINESS_OBSERVATION
  },
  {
    title: '微服务接入',
    key: 'environment-config',
    moduleId: MODULE_ID.ENVIRONMENT_CONFIGURATION
  },
  {
    title: 'AI 自动化',
    key: 'alarm-center',
    moduleId: MODULE_ID.ALARM_MANAGEMENT
  },
  {
    title: '用户管理',
    key: 'usermanage',
    moduleId: MODULE_ID.RESOURCE_CONTROL
  },
  {
    // CMDB 智能查询子应用：菜单在 sys_menu 目录里维护（模块 CMDB_QUERY），
    // 这里只是把「路径前缀 → 菜单模块」对上，左侧导航才能渲染出它的菜单树。
    title: 'CMDB 智能查询',
    key: 'cmdb',
    moduleId: MODULE_ID.CMDB_QUERY
  },
  {
    title: 'AI 能力平台',
    key: 'ai-platform',
    moduleId: MODULE_ID.AI_CAPABILITY
  },
  {
    title: '工作台',
    key: 'control',
    moduleId: MODULE_ID.WORK_BENCH
  },
  {
    title: '独立部署',
    key: 'single-deploy',
    moduleId: MODULE_ID.SINGLE_MENU
  }
]




export const usermenuList = [
  {
    name: '空间',
    parent: '/usermanage',
    path: '/space'
  },
  {
    name: '用户池',
    parent: '/usermanage',
    path: '/pool'
  },
  {
    name: '菜单',
    parent: '/usermanage',
    path: '/menu'
  }
]
