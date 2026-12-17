import { QueryClientProvider } from '@tanstack/react-query';
import { Onborda, OnbordaProvider } from 'onborda';
import { useEffect, useMemo, useState } from 'react';
import { createBrowserRouter, Navigate, RouterProvider, useNavigate } from 'react-router-dom';
import { Toaster } from 'sonner';

import { MCPHubPage } from './pages/mcp';
import { SkillHubPage } from './pages/skill';
import { RouteError } from '@/components/error/RouteError';
import { AppLayout } from '@/components/layout/AppLayout';
import { buildChatTour } from '@/components/tour/chatTourSteps';
import { TourCard } from '@/components/tour/TourCard';
import { UploadProvider } from '@/context/UploadContext';
import { subscribeToVoiceProfileChanges } from '@/hooks/useVoiceProfiles';
import { useTranslation } from '@/i18n/useI18n';
import { queryClient } from '@/lib/query-client';
import { PLATFORM_DEFAULTS, ensurePlatformDefaults } from '@/lib/platform';
import { ChannelPage } from '@/pages/channel';
import { KnowledgePage } from '@/pages/knowledge';
import { ChatPage } from '@/pages/chat';
import { CredentialPage } from '@/pages/credential';
import { SchedulePage } from '@/pages/schedule';
import { SetupPage } from '@/pages/setup';
import { VoiceProfilePage } from '@/pages/voice-profile';
import { GrantPage } from '@/pages/grant';
import { PackagesPage } from '@/pages/packages';
import { PortalPage } from '@/pages/portal';

function SetupPageRoute() {
	const navigate = useNavigate();
	return (
		<>
			<div className="h-screen">
				<SetupPage onComplete={() => navigate('/')} />
			</div>
			<Toaster richColors position="top-right" />
		</>
	);
}

// 作为子应用挂在 /ai-platform/ 下，路由要带 basename；
// 独立跑（dev server，base='/'）时 basename 为空串。
const BASE_NAME = (import.meta.env.BASE_URL ?? '/').replace(/\/$/, '');

/**
 * 知识库（文档库）没启用：服务端没有传 knowledge_base_manager，
 * 调 /knowledge_bases/* 会拿到 503「Knowledge base feature is disabled」。
 * 平台的领域知识走 CMDB 域 → 工作区 KNOWLEDGE.md，不依赖这个页面。
 */
function KnowledgeDisabled() {
	return (
		<div className="flex h-full flex-col items-center justify-center gap-2 p-8 text-center">
			<div className="text-lg font-medium">知识库未启用</div>
			<div className="max-w-md text-sm text-muted-foreground">
				当前平台没有配置文档知识库（knowledge_base_manager），
				所以这一页暂时不可用。平台的领域知识来自 CMDB 域，
				已物化到工作区的 KNOWLEDGE.md，Agent 对话里可直接用。
			</div>
		</div>
	);
}

const router = createBrowserRouter([
	{
		element: <AppLayout />,
		errorElement: <RouteError />,
		children: [
			{
				// Content-level boundary: a crash in a page replaces only
				// the Outlet area, so AppLayout (the icon rail / nav) stays
				// usable. The parent route keeps its own errorElement as a
				// last-resort catch-all for AppLayout/AppSidebar crashes.
				errorElement: <RouteError />,
				children: [
					{ path: '/', element: <Navigate to="/chat" replace /> },
					{
						path: '/chat/:agentId?/:sessionId?/:memberId?',
						element: <ChatPage />,
					},
					{ path: '/schedule', element: <SchedulePage /> },
					{ path: '/channel', element: <ChannelPage /> },
					{ path: '/credential', element: <CredentialPage /> },
					{ path: '/mcp', element: <MCPHubPage /> },
					{ path: '/mcp/:hubId', element: <MCPHubPage /> },
					{ path: '/skill', element: <SkillHubPage /> },
					{ path: '/skill/:hubId', element: <SkillHubPage /> },
					{ path: '/knowledge', element: <KnowledgePage /> },
					{ path: '/knowledge/:kbId', element: <KnowledgePage /> },
					{ path: '/voice-profile', element: <VoiceProfilePage /> },
					{ path: '/grant', element: <GrantPage /> },
					{ path: '/packages', element: <PackagesPage /> },
					{ path: '/portal', element: <PortalPage /> },
					{
						// 兜底：直接打开 /ai-platform/index.html（浮窗 iframe 就用这个地址）时，
						// 路径落在 basename 之外，会 404 —— 这里统一带回对话页。
						path: '*',
						element: <Navigate to="/chat" replace />,
					},
				],
			},
		],
	},
	{ path: '/setup', element: <SetupPageRoute />, errorElement: <RouteError /> },
], { basename: BASE_NAME });

function App() {
	const { t } = useTranslation();
	// 平台子应用：地址/用户名内置好，直接进，不显示「连接到服务器」
	const [setupComplete, setSetupComplete] = useState(() => {
		ensurePlatformDefaults();
		return PLATFORM_DEFAULTS.configured || !!localStorage.getItem('server_url');
	});
	const tours = useMemo(() => [buildChatTour(t)], [t]);
	useEffect(subscribeToVoiceProfileChanges, []);

	if (!setupComplete) {
		return <SetupPage onComplete={() => setSetupComplete(true)} />;
	}

	return (
		<QueryClientProvider client={queryClient}>
			<OnbordaProvider>
				<Onborda
					steps={tours}
					cardComponent={TourCard}
					shadowOpacity="0.6"
					cardTransition={{ type: 'spring', duration: 0.4 }}
				>
					<UploadProvider>
						<RouterProvider router={router} />
					</UploadProvider>
					<Toaster richColors position="top-right" />
				</Onborda>
			</OnbordaProvider>
		</QueryClientProvider>
	);
}

export default App;
