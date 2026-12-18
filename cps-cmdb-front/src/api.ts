import axios from "axios";

/**
 * CMDB 智能查询子应用的接口层 —— **只有资源域**（对话统一在 AI 能力平台做）。
 *
 * CMDB 资源域（资源/拓扑/统计/检索）→ /api/cmdb/*（cps-cmdb-service :9070）
 *
 * Token 从宿主主应用的 localStorage.userinfo 里取（子应用不自己存凭据）。
 */
export type ApiRecord = Record<string, any>;

function getSession(): ApiRecord {
  try {
    const raw = window.localStorage.getItem("userinfo");
    if (!raw) return {};
    const envelope = JSON.parse(raw);
    return envelope?.value && typeof envelope.value === "object" ? envelope.value : envelope;
  } catch {
    return {};
  }
}

function makeClient() {
  const client = axios.create({ timeout: 60_000 });
  client.interceptors.request.use((config) => {
    const session = getSession();
    config.headers = config.headers || {};
    if (session.token) {
      config.headers.token = session.token;
    }
    // 身份头：后端不再验 token，改由客户端带身份
    if (session.user_name) {
      config.headers["X-Account"] = session.user_name;
    }
    if (session.workspace_id && !config.headers["Workspace-Id"]) {
      config.headers["Workspace-Id"] = session.workspace_id;
    }
    return config;
  });
  return client;
}

const client = makeClient();

/**
 * token 失效/过期：清掉会话并回门户登录页。
 *
 * 子应用自己不签发 token（用的是宿主的），所以过期只能由门户处理，
 * 这里把失效信号转成一次「跳登录」，避免用户对着一个永远报错的页面。
 */
function sessionExpired() {
  try {
    localStorage.removeItem("userinfo");
  } catch {
    /* ignore */
  }
  if (!window.location.pathname.startsWith("/login")) {
    window.location.href = "/login";
  }
}

/** 后端统一返回 {code,message,data}，code != 200 视为业务失败。 */
function unwrap(response: { data?: ApiRecord }) {
  const body = response.data || {};
  if (body.code !== undefined && body.code !== 200) {
    if (body.code === 401) sessionExpired();
    throw new Error(body.message || "接口返回失败");
  }
  return body.data;
}

// ------------------------------------------------------------------ CMDB 资源域

export const ciTypes = () => client.get("/api/cmdb/ci-types").then(unwrap);
export const deptTree = () => client.get("/api/cmdb/dept-tree").then(unwrap);
export const ciList = (params: ApiRecord) => client.get("/api/cmdb/ci", { params }).then(unwrap);
export const ciDetail = (ciId: number) =>
  client.get("/api/cmdb/ci/detail", { params: { ciId } }).then(unwrap);
export const ciRelations = (ciId: number) =>
  client.get(`/api/cmdb/ci/${ciId}/relations`).then(unwrap);
export const topo = (ciId: number, templateId?: number) =>
  client.get(`/api/cmdb/ci/${ciId}/topo`, { params: { templateId } }).then(unwrap);
/** 整个应用的拓扑（应用 → 数据库/中间件/负载均衡 → 虚拟机 → 物理机） */
export const appTopo = (ciId: number) =>
  client.get("/api/cmdb/topo", { params: { ciId } }).then(unwrap);
/** 应用清单（类型 APP） */
export const appList = (pageSize = 100) =>
  client.get("/api/cmdb/ci", { params: { typeCode: "APP", pageNo: 1, pageSize } }).then(unwrap);
export const statMy = () => client.get("/api/cmdb/stat/my").then(unwrap);
export const statDept = (deptId?: number) =>
  client.get("/api/cmdb/stat/dept", { params: { deptId } }).then(unwrap);
export const search = (keyword: string) =>
  client.get("/api/cmdb/search", { params: { keyword } }).then(unwrap);
