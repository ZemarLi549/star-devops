/* =====================================================================
 * 浮窗 AI 助手（框架无关，任何页面都能一行接入）
 *
 * 用法（宿主页面）：
 *   <script src="/ai-widget.js"></script>
 *
 * 可选参数（data-*）：
 *   data-ai-widget-src     浮窗里打开的地址，默认 /ai-platform/index.html?embed=1
 *   data-ai-widget-title   浮窗标题，默认「AI 助手」
 *   data-ai-widget-open    默认是否展开：1=展开 0=收起（默认收起）
 *   data-ai-widget-width   浮窗宽度（px，默认 460）
 *   data-ai-widget-height  浮窗高度（px，默认 640）
 *
 * 特点：
 *   - 纯 DOM，无框架依赖（Vue / React / 原生页面都能用）
 *   - 与 AI 能力平台同源 → iframe 里能直接读 localStorage.userinfo 的 token
 *   - iframe 内点「关闭」→ postMessage 通知这里收起浮窗
 *   - 展开状态记在 localStorage，刷新页面还在
 *   - **按钮可拖动**：按住「AI 助手」胶囊拖到任意位置，位置记在 localStorage；
 *     双击按钮恢复右下角默认位置；浮窗会按按钮所在位置自动决定往左开还是往右开
 * ===================================================================== */
(function () {
	'use strict';

	if (window.__AI_WIDGET_LOADED__) return;
	window.__AI_WIDGET_LOADED__ = true;

	var script = document.currentScript || (function () {
		var all = document.getElementsByTagName('script');
		for (var i = all.length - 1; i >= 0; i--) {
			if ((all[i].src || '').indexOf('ai-widget.js') >= 0) return all[i];
		}
		return null;
	})();

	function attr(name, fallback) {
		if (!script) return fallback;
		var v = script.getAttribute(name);
		return v === null || v === undefined ? fallback : v;
	}

	var SRC = attr('data-ai-widget-src', '/ai-platform/index.html?embed=1');
	var TITLE = attr('data-ai-widget-title', 'AI 助手');
	var WIDTH = parseInt(attr('data-ai-widget-width', '460'), 10) || 460;
	var HEIGHT = parseInt(attr('data-ai-widget-height', '640'), 10) || 640;
	var STORE_KEY = 'ai_widget_open';
	var POS_KEY = 'ai_widget_pos';
	var MARGIN = 20;

	/* 不在 AI 能力平台自己的页面里显示（避免自己套自己） */
	if (/(^|\/)ai-platform(\/|$)/.test(window.location.pathname)) return;

	function readState() {
		try { return window.localStorage.getItem(STORE_KEY) === '1'; } catch (e) { return false; }
	}
	function writeState(open) {
		try { window.localStorage.setItem(STORE_KEY, open ? '1' : '0'); } catch (e) { /* ignore */ }
	}
	/* 拖动后的位置（视口坐标）；null = 用默认的右下角 */
	function readPos() {
		try {
			var v = JSON.parse(window.localStorage.getItem(POS_KEY));
			if (v && typeof v.x === 'number' && typeof v.y === 'number') return v;
		} catch (e) { /* ignore */ }
		return null;
	}
	function writePos(p) {
		try { window.localStorage.setItem(POS_KEY, JSON.stringify(p)); } catch (e) { /* ignore */ }
	}

	var root, panel, iframe, toggleBtn, titleEl;

	function ensureStyle(host) {
		/* 样式挂在**自己的根节点**上，不往 document.head 里塞：
		 * 在 qiankun 沙箱里 document 可能是被代理过的，
		 * appendChild 到 head 会「成功」但元素并不在真实文档里，
		 * 结果样式一条都没生效（浮窗变成普通块级元素跑到底部）。
		 * 挂在自己根节点上既保证生效，也不会污染宿主页面的样式。 */
		if (host.querySelector('#ai-widget-style')) return;
		var style = document.createElement('style');
		style.id = 'ai-widget-style';
		style.textContent = [
			'.ai-widget-root{position:fixed;right:20px;bottom:20px;z-index:2147483000;font-family:inherit;}',
			'.ai-widget-toggle{display:flex;align-items:center;gap:8px;padding:10px 16px;border-radius:999px;',
			'  border:none;cursor:grab;color:#fff;font-size:14px;line-height:1;',
			'  background:linear-gradient(135deg,#2563eb,#1d4ed8);box-shadow:0 8px 24px rgba(29,78,216,.35);',
			'  user-select:none;-webkit-user-select:none;touch-action:none;}',
			'.ai-widget-toggle:hover{filter:brightness(1.08)}',
			'.ai-widget-toggle.dragging{cursor:grabbing;filter:brightness(1.08)}',
			'.ai-widget-toggle svg{width:18px;height:18px;pointer-events:none}',
			'.ai-widget-toggle span{pointer-events:none}',
			'.ai-widget-panel{position:absolute;right:0;bottom:56px;width:' + WIDTH + 'px;height:' + HEIGHT + 'px;',
			'  background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 18px 50px rgba(15,23,42,.28);',
			'  display:none;flex-direction:column;border:1px solid rgba(15,23,42,.08);}',
			'.ai-widget-panel.open{display:flex}',
			/* 按钮被拖到左边时，浮窗往右开；被拖到右边时往左开 */
			'.ai-widget-panel.to-right{right:auto;left:0}',
			/* 上方空间不够时改成往下开 */
			'.ai-widget-panel.below{bottom:auto;top:56px}',
			'.ai-widget-head{display:flex;align-items:center;justify-content:space-between;height:44px;padding:0 12px;',
			'  background:#f8fafc;border-bottom:1px solid rgba(15,23,42,.08);font-size:13px;color:#0f172a;}',
			'.ai-widget-head button{border:none;background:transparent;cursor:pointer;font-size:18px;line-height:1;color:#64748b;padding:4px 6px;border-radius:6px}',
			'.ai-widget-head button:hover{background:#e2e8f0;color:#0f172a}',
			'.ai-widget-frame{flex:1;border:0;width:100%;height:100%}',
			'@media (max-width:768px){.ai-widget-panel{width:calc(100vw - 32px);height:70vh}}'
		].join('');
		host.appendChild(style);
	}

	function build() {
		root = document.createElement('div');
		root.className = 'ai-widget-root';
		/* 关键定位用内联样式兜底（万一样式表没生效，浮窗也还在右下角） */
		root.style.cssText = 'position:fixed;right:20px;bottom:20px;z-index:2147483000;';
		ensureStyle(root);

		panel = document.createElement('div');
		panel.className = 'ai-widget-panel';

		titleEl = document.createElement('span');
		titleEl.textContent = TITLE;

		var head = document.createElement('div');
		head.className = 'ai-widget-head';
		var closeBtn = document.createElement('button');
		closeBtn.type = 'button';
		closeBtn.title = '收起';
		closeBtn.innerHTML = '&times;';
		closeBtn.addEventListener('click', function () { setOpen(false); });
		head.appendChild(titleEl);
		head.appendChild(closeBtn);

		iframe = document.createElement('iframe');
		iframe.className = 'ai-widget-frame';
		iframe.title = TITLE;
		iframe.src = SRC;

		panel.appendChild(head);
		panel.appendChild(iframe);

		toggleBtn = document.createElement('button');
		toggleBtn.type = 'button';
		toggleBtn.className = 'ai-widget-toggle';
		toggleBtn.title = '拖动可移动位置，双击复位';
		toggleBtn.innerHTML =
			'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
			'<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg><span>' + TITLE + '</span>';

		root.appendChild(panel);
		root.appendChild(toggleBtn);
		document.body.appendChild(root);

		bindDrag();
	}

	/* ---------------- 拖动 ---------------- */

	var drag = null;      /* 拖动中的状态 */
	var suppressClick = false;  /* 刚拖完 → 接下来的 click 不算点击 */

	/** 把根节点放到视口坐标 (x, y)，并夹在可视范围内 */
	function placeRoot(x, y) {
		var w = root.offsetWidth || 120;
		var h = root.offsetHeight || 44;
		var maxX = Math.max(0, window.innerWidth - w);
		var maxY = Math.max(0, window.innerHeight - h);
		x = Math.max(0, Math.min(x, maxX));
		y = Math.max(0, Math.min(y, maxY));
		/* 从「right/bottom 定位」切成「left/top 定位」，才能自由摆放 */
		root.style.right = 'auto';
		root.style.bottom = 'auto';
		root.style.left = Math.round(x) + 'px';
		root.style.top = Math.round(y) + 'px';
		/* 位置变了，面板开着的话方向/高度要跟着重算 */
		if (isOpen) updatePanelPlacement();
		return { x: Math.round(x), y: Math.round(y) };
	}

	/** 恢复默认的右下角位置 */
	function resetPos() {
		root.style.left = '';
		root.style.top = '';
		root.style.right = MARGIN + 'px';
		root.style.bottom = MARGIN + 'px';
		writePos(null);
	}

	function bindDrag() {
		toggleBtn.addEventListener('pointerdown', function (ev) {
			if (ev.button !== undefined && ev.button !== 0) return;
			var r = root.getBoundingClientRect();
			drag = {
				dx: ev.clientX - r.left,
				dy: ev.clientY - r.top,
				startX: ev.clientX,
				startY: ev.clientY,
				moved: false
			};
			try { toggleBtn.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
		});

		toggleBtn.addEventListener('pointermove', function (ev) {
			if (!drag) return;
			var dx = ev.clientX - drag.startX;
			var dy = ev.clientY - drag.startY;
			/* 阈值：小于 4px 视为普通点击，不进入拖动 */
			if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 4) return;
			if (!drag.moved) {
				drag.moved = true;
				toggleBtn.classList.add('dragging');
			}
			ev.preventDefault();
			placeRoot(ev.clientX - drag.dx, ev.clientY - drag.dy);
		});

		function endDrag(ev) {
			if (!drag) return;
			if (drag.moved) {
				suppressClick = true;
				writePos({ x: parseInt(root.style.left, 10) || 0, y: parseInt(root.style.top, 10) || 0 });
			}
			drag = null;
			toggleBtn.classList.remove('dragging');
			try { toggleBtn.releasePointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
		}
		toggleBtn.addEventListener('pointerup', endDrag);
		toggleBtn.addEventListener('pointercancel', endDrag);

		toggleBtn.addEventListener('click', function () {
			/* 拖动刚结束 → 这一下 click 不算「打开/收起」 */
			if (suppressClick) { suppressClick = false; return; }
			setOpen(!panel.classList.contains('open'));
		});

		/* 双击复位到右下角 */
		toggleBtn.addEventListener('dblclick', function () {
			resetPos();
		});

		/* 窗口尺寸变了 → 把按钮夹回可视范围 */
		window.addEventListener('resize', function () {
			if (root.style.left) placeRoot(parseInt(root.style.left, 10) || 0, parseInt(root.style.top, 10) || 0);
			updatePanelPlacement();
		});
	}

	/**
	 * 浮窗往哪边开、开多高：跟着按钮所在位置走，**别跑到屏幕外**。
	 *  - 横向：哪边空间大往哪边开（往右开 = 面板左边缘对齐按钮左边缘）
	 *  - 纵向：上、下哪边空间大往哪边开
	 *  - 高度：按可用空间收敛（max-height），避免超出视口
	 */
	function updatePanelPlacement() {
		if (!panel || !root) return;
		var r = root.getBoundingClientRect();
		var h = r.height || 44;

		/* 横向：往右开能用的宽度 = 视口宽 - 按钮左边；往左开 = 按钮右边 */
		var roomRight = window.innerWidth - r.left;
		var roomLeft = r.right;
		panel.classList.toggle('to-right', roomRight >= roomLeft);

		/* 纵向：面板贴着按钮，留 56px 的间距 */
		var roomAbove = r.top + h - 56;
		var roomBelow = window.innerHeight - (r.top + 56);
		var useBelow = roomBelow >= roomAbove;
		panel.classList.toggle('below', useBelow);

		/* 高度收敛到可用空间（最少 240px，最多 HEIGHT） */
		var avail = useBelow ? roomBelow : roomAbove;
		panel.style.maxHeight = Math.max(240, Math.min(HEIGHT, avail)) + 'px';
	}

	var isOpen = false;

	function setOpen(open) {
		isOpen = !!open;
		panel.classList.toggle('open', isOpen);
		toggleBtn.style.display = isOpen ? 'none' : 'flex';
		writeState(isOpen);
		if (isOpen && iframe && !iframe.getAttribute('src')) iframe.src = SRC;
		if (isOpen) updatePanelPlacement();
	}

	window.addEventListener('message', function (ev) {
		if (!ev.data || typeof ev.data !== 'object') return;
		if (ev.data.type === 'ai-widget:close') setOpen(false);
	});

	/* 调试用：window.__aiWidget.setOpen(true/false) */
	window.__aiWidget = {
		setOpen: setOpen,
		isOpen: function () { return isOpen; },
		resetPos: resetPos,
		instances: (window.__aiWidget && window.__aiWidget.instances || 0) + 1
	};

	function boot() {
		build();
		/* 先恢复上次拖到的位置（没有就用默认右下角）。
		 * 顺序很关键：必须**先定位、再开面板** ——
		 * 面板往左开还是往右开、往上下哪个方向开，是按按钮的最终位置算的；
		 * 反过来的话，面板会按旧位置算方向，位置一恢复就跑出屏幕外。 */
		var pos = readPos();
		if (pos) placeRoot(pos.x, pos.y);
		/* 默认收起（除非 data-ai-widget-open="1" 或上次是展开的） */
		var wantOpen = attr('data-ai-widget-open', '0') === '1' || readState();
		setOpen(wantOpen);
	}

	if (document.readyState === 'loading') {
		document.addEventListener('DOMContentLoaded', boot);
	} else {
		boot();
	}
})();
