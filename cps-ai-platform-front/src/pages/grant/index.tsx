import { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import {
	Table,
	TableBody,
	TableCell,
	TableHead,
	TableHeader,
	TableRow,
} from '@/components/ui/table';
import {
	Select,
	SelectContent,
	SelectItem,
	SelectTrigger,
	SelectValue,
} from '@/components/ui/select';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { RefreshCw, Trash2, UserPlus } from 'lucide-react';
import { platformApi } from '@/api/platform';

/**
 * 授权下放：部门 / 角色 / 人员 → AI 能力。
 *
 * 框架的 Skill / MCP Hub 是**全局可见**的，不知道平台的部门角色体系，
 * 这一页是我们自己加的 —— 决定「谁能用哪些能力」「数据范围多大」。
 */
export function GrantPage() {
	const [grants, setGrants] = useState<any[]>([]);
	const [capabilities, setCapabilities] = useState<any[]>([]);
	const [scope, setScope] = useState<any>(null);
	const [loading, setLoading] = useState(false);
	const [subjectType, setSubjectType] = useState('dept');
	const [subjectId, setSubjectId] = useState('');
	const [targetCode, setTargetCode] = useState('');
	const [dataScope, setDataScope] = useState('dept_sub');
	const [grantedBy, setGrantedBy] = useState('');

	const load = useCallback(async () => {
		setLoading(true);
		try {
			const [g, c] = await Promise.all([
				platformApi.listGrant(),
				platformApi.capabilities(),
			]);
			setGrants(g ?? []);
			setCapabilities(c?.granted ?? []);
			setScope(c ?? null);
		} catch (e: any) {
			toast.error(e?.message ?? '加载授权失败');
		} finally {
			setLoading(false);
		}
	}, []);

	useEffect(() => {
		load();
	}, [load]);

	const add = async () => {
		if (!subjectId || !targetCode) {
			toast.error('请填写主体与能力');
			return;
		}
		try {
			await platformApi.saveGrant({
				subject_type: subjectType,
				subject_id: subjectId,
				target_type: 'plugin',
				target_code: targetCode,
				scope: dataScope,
				granted_by: grantedBy,
			});
			toast.success('授权已保存');
			setSubjectId('');
			setTargetCode('');
			load();
		} catch (e: any) {
			toast.error(e?.message ?? '保存失败');
		}
	};

	const remove = async (id: number) => {
		try {
			await platformApi.deleteGrant({ grant_id: id });
			toast.success('已删除');
			load();
		} catch (e: any) {
			toast.error(e?.message ?? '删除失败');
		}
	};

	return (
		<div className='p-6 space-y-6'>
			<div className='flex items-center justify-between'>
				<div>
					<h1 className='text-xl font-semibold'>授权下放</h1>
					<p className='text-sm text-muted-foreground mt-1'>
						决定「谁能用哪些能力」。命中多条授权时取并集；数据范围同时约束可见的资源。
					</p>
				</div>
				<Button variant='outline' size='sm' onClick={load}>
					<RefreshCw className='size-4' />
					刷新
				</Button>
			</div>

			<Tabs defaultValue='list'>
				<TabsList>
					<TabsTrigger value='list'>授权列表</TabsTrigger>
					<TabsTrigger value='new'>新增授权</TabsTrigger>
				</TabsList>

				<TabsContent value='list' className='space-y-3'>
					<Table>
						<TableHeader>
							<TableRow>
								<TableCell>主体</TableCell>
								<TableCell>能力</TableCell>
								<TableCell>数据范围</TableCell>
								<TableCell>授权人</TableCell>
								<TableCell />
							</TableRow>
						</TableHeader>
						<TableBody>
							{grants.map((g) => (
								<TableRow key={g.grant_id}>
									<TableCell>
										{{ dept: '部门', role: '角色', user: '人员' }[g.subject_type as string] ??
											g.subject_type}{' '}
										{g.subject_name || g.subject_id}
									</TableCell>
									<TableCell>
										<span className='text-xs text-muted-foreground'>{g.target_type}</span>{' '}
										{g.target_code}
									</TableCell>
									<TableCell>
										{{
											all: '全部资源',
											dept: '本部门',
											dept_sub: '本部门及子部门',
											self: '仅本人维护',
										}[g.scope as string] ?? g.scope}
									</TableCell>
									<TableCell>{g.granted_by ?? '-'}</TableCell>
									<TableCell className='text-right'>
										<Button
											variant='ghost'
											size='sm'
											onClick={() => remove(g.grant_id)}
										>
											<Trash2 className='size-4' />
										</Button>
									</TableCell>
								</TableRow>
							))}
							{grants.length === 0 && (
								<TableRow>
									<TableCell colSpan={5} className='text-center text-muted-foreground py-8'>
										还没有授权记录
									</TableCell>
								</TableRow>
							)}
						</TableBody>
					</Table>
				</TabsContent>

				<TabsContent value='new' className='space-y-4 max-w-xl'>
					<div className='space-y-2'>
						<Label>主体类型</Label>
						<Select value={subjectType} onValueChange={setSubjectType}>
							<SelectTrigger className='w-full'>
								<SelectValue />
							</SelectTrigger>
							<SelectContent>
								<SelectItem value='dept'>部门</SelectItem>
								<SelectItem value='role'>角色</SelectItem>
								<SelectItem value='user'>人员</SelectItem>
							</SelectContent>
						</Select>
					</div>
					<div className='space-y-2'>
						<Label>主体</Label>
						<Input
							value={subjectId}
							onChange={(e) => setSubjectId(e.target.value)}
							placeholder='部门 id / 角色 id / 账号'
						/>
					</div>
					<div className='space-y-2'>
						<Label>能力</Label>
						<Select value={targetCode} onValueChange={setTargetCode}>
							<SelectTrigger className='w-full'>
								<SelectValue placeholder='选择能力' />
							</SelectTrigger>
							<SelectContent>
								{capabilities.map((c) => (
									<SelectItem key={c.code} value={c.code}>
										{c.kind} · {c.name ?? c.code}
									</SelectItem>
								))}
							</SelectContent>
						</Select>
					</div>
					<div className='space-y-2'>
						<Label>数据范围</Label>
						<Select value={dataScope} onValueChange={setDataScope}>
							<SelectTrigger className='w-full'>
								<SelectValue />
							</SelectTrigger>
							<SelectContent>
								<SelectItem value='all'>全部资源</SelectItem>
								<SelectItem value='dept'>本部门</SelectItem>
								<SelectItem value='dept_sub'>本部门及子部门</SelectItem>
								<SelectItem value='self'>仅本人维护</SelectItem>
							</SelectContent>
						</Select>
					</div>
					<div className='space-y-2'>
						<Label>授权人</Label>
						<Input
							value={grantedBy}
							onChange={(e) => setGrantedBy(e.target.value)}
							placeholder='留空取当前登录账号'
						/>
					</div>
					<Button onClick={add}>
						<UserPlus className='size-4' />
						保存授权
					</Button>
					{scope && (
						<p className='text-xs text-muted-foreground'>
							当前账号数据范围：{scope.scope}
							{scope.deptPaths?.length ? `（${scope.deptPaths.join(' / ')}）` : ''}
						</p>
					)}
				</TabsContent>
			</Tabs>
		</div>
	);
}
