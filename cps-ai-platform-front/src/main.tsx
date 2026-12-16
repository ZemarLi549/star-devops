import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { qiankunWindow, renderWithQiankun } from 'vite-plugin-qiankun/dist/helper';

import './index.css';
import './i18n';
import App from './App.tsx';
import { TooltipProvider } from '@/components/ui/tooltip.tsx';

let root: ReturnType<typeof createRoot> | null = null;

function render(props: Record<string, unknown> = {}) {
	const container = (props['container'] as HTMLElement) ?? document.getElementById('root')!;
	root = createRoot(container);
	root.render(
		<StrictMode>
			<TooltipProvider>
				<App {...(props as any)} />
			</TooltipProvider>
		</StrictMode>,
	);
}

// 作为 qiankun 子应用挂进宿主（/ai-platform/）；独立跑就直接渲染
if (qiankunWindow.__POWERED_BY_QIANKUN__) {
	renderWithQiankun({
		bootstrap: () => Promise.resolve(),
		mount: (props) => render(props),
		unmount: () => {
			root?.unmount();
			root = null;
		},
		update: () => Promise.resolve(),
	});
} else {
	render();
}
