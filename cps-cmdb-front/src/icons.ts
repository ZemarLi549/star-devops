/**
 * 资源类型图标（24x24 线性图标）。
 *
 * 拓扑图里每个资源类型要有**一眼能分辨**的图标，纯靠颜色不够（颜色在
 * 深浅背景下差别大，而且色盲用户分辨不了）。
 * 这里手写 SVG 路径，注入类型色后生成 data URL，ECharts 的
 * `symbol: 'image://…'` 直接能画。
 *
 * 注意：ci_type.icon 里存的是 iconfont 类名（icon-yingyong 之类），
 * 不能直接当图片用，所以另起一套。
 */

/** 每个类型的图标路径（24x24 视框，线性描边） */
const ICON_PATHS: Record<string, string> = {
  // 应用系统：浏览器窗口里的应用宫格
  APP:
    '<rect x="3" y="4" width="18" height="16" rx="2.5"/>' +
    '<path d="M3 9h18"/>' +
    '<path d="M6.2 6.5h.01M9 6.5h.01"/>' +
    '<rect x="6.5" y="12.5" width="4.2" height="4.2" rx="1"/>' +
    '<rect x="13.3" y="12.5" width="4.2" height="4.2" rx="1"/>',
  // 数据库：圆柱
  DB:
    '<ellipse cx="12" cy="6" rx="7" ry="3"/>' +
    '<path d="M5 6v6c0 1.66 3.13 3 7 3s7-1.34 7-3V6"/>' +
    '<path d="M5 12v6c0 1.66 3.13 3 7 3s7-1.34 7-3v-6"/>',
  // 中间件：叠层
  MIDDLE:
    '<path d="M12 3 3 7.5l9 4.5 9-4.5L12 3Z"/>' +
    '<path d="m3 12.5 9 4.5 9-4.5"/>' +
    '<path d="m3 17 9 4.5 9-4.5"/>',
  // 虚拟机：显示器
  VM:
    '<rect x="2.5" y="4" width="19" height="12.5" rx="2"/>' +
    '<path d="M8.5 20.5h7"/>' +
    '<path d="M12 16.5v4"/>',
  // 物理机：服务器机柜
  PHYSICAL:
    '<rect x="4" y="3" width="16" height="18" rx="2"/>' +
    '<path d="M4 9h16M4 15h16"/>' +
    '<path d="M7.4 6h.01M7.4 12h.01M7.4 18h.01"/>',
  // 负载均衡：一个入口分到两个出口
  LB:
    '<circle cx="12" cy="5" r="2.2"/>' +
    '<circle cx="5.5" cy="19" r="2.2"/>' +
    '<circle cx="18.5" cy="19" r="2.2"/>' +
    '<path d="M12 7.2v3.6"/>' +
    '<path d="M12 10.8H5.5v6M12 10.8h6.5v6"/>',
};

const DEFAULT_ICON =
  '<rect x="4" y="4" width="16" height="16" rx="3"/>' +
  '<path d="M8.5 12h7"/>';

/** 取某类型的图标路径 */
export function iconPath(typeCode?: string): string {
  if (!typeCode) return DEFAULT_ICON;
  return ICON_PATHS[typeCode.toUpperCase()] || DEFAULT_ICON;
}

/** 生成 24x24 的图标 SVG（线性描边，颜色可传） */
export function iconSvg(typeCode?: string, color = "#5470c6"): string {
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" ` +
    `stroke="${color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">` +
    iconPath(typeCode) +
    `</svg>`
  );
}

/** 图标 data URL（ECharts 的 symbol / <img> 都能直接用） */
export function iconDataUrl(typeCode?: string, color = "#5470c6"): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(iconSvg(typeCode, color))}`;
}

/** 估算文本宽度：中文按 1 个字宽，英文/数字按 0.55 */
function measure(text: string, fontSize: number): number {
  let w = 0;
  for (const ch of text) {
    w += /[⺀-鿿＀-￯]/.test(ch) ? fontSize : fontSize * 0.55;
  }
  return w;
}

/** 按最大宽度截断（超出加省略号） */
export function truncateText(text: string, fontSize: number, maxWidth: number): string {
  const src = text || "";
  if (measure(src, fontSize) <= maxWidth) return src;
  let out = "";
  for (const ch of src) {
    if (measure(out + ch + "…", fontSize) > maxWidth) break;
    out += ch;
  }
  return out + "…";
}

/** 拓扑节点卡片的尺寸 */
export const NODE_W = 176;
export const NODE_H = 56;

/**
 * 生成拓扑节点卡片 SVG（白底圆角卡片 + 类型色图标块 + 名称 + 类型名）。
 *
 * 整张卡片做成图片交给 ECharts 当 symbol 画 —— 这样图标、留白、文字排版
 * 完全可控，比「矩形 + 居中一行白字」好看得多，也不依赖图元组的排版能力。
 */
export function nodeCardSvg(opts: {
  name: string;
  typeName?: string;
  typeCode?: string;
  color: string;
}): string {
  const { name, typeName = "", typeCode, color } = opts;
  const ICON = 32;
  const ICON_X = 10;
  const ICON_Y = (NODE_H - ICON) / 2;
  const TEXT_X = ICON_X + ICON + 10;
  const maxTextW = NODE_W - TEXT_X - 10;

  const title = truncateText(name, 13, maxTextW);
  const sub = truncateText(typeName, 11, maxTextW);

  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${NODE_W}" height="${NODE_H}" viewBox="0 0 ${NODE_W} ${NODE_H}">` +
    // 卡片
    `<rect x="0.75" y="0.75" width="${NODE_W - 1.5}" height="${NODE_H - 1.5}" rx="10" fill="#ffffff" stroke="#e3e9f2" stroke-width="1.5"/>` +
    // 图标底板（类型色的浅底）
    `<rect x="${ICON_X}" y="${ICON_Y}" width="${ICON}" height="${ICON}" rx="8" fill="${color}" fill-opacity="0.12"/>` +
    // 图标本体（24x24 缩放到 32x32）
    `<g transform="translate(${ICON_X} ${ICON_Y}) scale(${ICON / 24})" fill="none" stroke="${color}" ` +
    `stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">${iconPath(typeCode)}</g>` +
    // 名称 + 类型
    `<text x="${TEXT_X}" y="${ICON_Y + 15}" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif" ` +
    `font-size="13" fill="#2b3442">${escapeXml(title)}</text>` +
    (sub
      ? `<text x="${TEXT_X}" y="${ICON_Y + 31}" font-family="-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif" ` +
        `font-size="11" fill="#98a4b3">${escapeXml(sub)}</text>`
      : "") +
    `</svg>`
  );
}

/** 节点卡片的 data URL */
export function nodeCardDataUrl(opts: {
  name: string;
  typeName?: string;
  typeCode?: string;
  color: string;
}): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(nodeCardSvg(opts))}`;
}

/** XML 转义（节点名里可能有 & < >） */
function escapeXml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
