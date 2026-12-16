import { useCallback, useEffect, useRef, useState } from 'react';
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
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Download, Package, RefreshCw, Upload } from 'lucide-react';
import { platformApi } from '@/api/platform';

/**
 * 能力包（zip）管理。
 *
 * 一个 zip = 一个能力：
 *   技能包  <code>/SKILL.md（frontmatter 要有 name + description）+ 可选 scripts/ references/ assets/
 *   插件包  manifest.json（plugin_code / name / type / entry / config）
 *
 * 导入后会立刻重建 AgentScope 工作区（技能目录 + tools.json）。
 */
export function PackagesPage() {
	const [skills, setSkills] = useState<any[]>([]);
	const [plugins, setPlugins] = useState<any[]>([]);
	const [loading, setLoading] = useState(false);
	const fileRef = useRef<HTMLInputElement>(null);
	const kindRef = useRef<'skill' | 'plugin'>('skill');

	const load = useCallback(async () => {
		setLoading(true);
		try {
			const [s, p] = await Promise.all([
				platformApi.listSkill(),
				platformApi.listPlugin(),
			]);
			setSkills(s ?? []);
			setPlugins(p ?? []);
		} catch (e: any) {
			toast.error(e?.message ?? '加载失败');
		} finally {
			setLoading(false);
		}
	}, []);

	useEffect(() => {
		load();
	}, [load]);

	const pick = (kind: 'skill' | 'plugin') => {
		kindRef.current = kind;
		fileRef.current?.click();
	};

	const onFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
		const file = e.target.files?.[0];
		e.target.value = '';
		if (!file) return;
		try {
			const res: any = await platformApi.importPackage(kindRef.current, file);
			toast.success(`已导入 ${res?.code}，工作区已重建`);
			load();
		} catch (err: any) {
			toast.error(err?.message ?? '导入失败');
		}
	};

	const doExport = async (kind: 'skill' | 'plugin', code: string) => {
		try {
			const blob = await platformApi.exportPackage(kind, code);
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = `${code}.zip`;
			a.click();
			URL.revokeObjectURL(url);
		} catch (e: any) {
			toast.error(e?.message ?? '导出失败（该能力可能没导入过包）');
		}
	};

	const row = (title: string, items: any[], codeKey: string, kind: 'skill' | 'plugin') => (
		<div className='space-y-2'>
			<div className='flex items-center justify-between'>
				<h2 className='text-sm font-medium text-muted-foreground'>{title}</h2>
				<Button variant='outline' size='sm' onClick={() => pick(kind)}>
					<Upload className='size-4' />
					导入 {kind} 包 (zip)
				</Button>
			</div>
			<Table>
				<TableHeader>
					<TableRow>
						<TableCell>编码</TableCell>
						<TableCell>名称</TableCell>
						<TableCell>版本 / 类型</TableCell>
						<TableCell>状态</TableCell>
						<TableCell />
					</TableRow>
				</TableHeader>
				<TableBody>
					{items.map((s) => (
						<TableRow key={s[codeKey]}>
							<TableCell className='font-mono text-xs'>{s[codeKey]}</TableCell>
							<TableCell>{s.name}</TableCell>
							<TableCell className='text-xs text-muted-foreground'>
								{s.version ?? s.type}
							</TableCell>
							<TableCell>
								<span className='text-xs'>
									{s.status === 'enabled' ? '启用' : '停用'}
								</span>
							</TableCell>
							<TableCell className='text-right'>
								<Button
									variant='ghost'
									size='sm'
									onClick={() => doExport(kind, s[codeKey])}
								>
									<Download className='size-4' />
								</Button>
							</TableCell>
						</TableRow>
					))}
					{items.length === 0 && (
						<TableRow>
							<TableCell colSpan={5} className='text-center text-muted-foreground py-8'>
								暂无
							</TableCell>
						</TableRow>
					)}
				</TableBody>
			</Table>
		</div>
	);

	return (
		<div className='p-6 space-y-6'>
			<div className='flex items-center justify-between'>
				<div>
					<h1 className='text-xl font-semibold'>能力包</h1>
					<p className='text-sm text-muted-foreground mt-1'>
						一个 zip 一个能力，导入后立刻重建工作区。
					</p>
				</div>
				<Button variant='outline' size='sm' onClick={load}>
					<RefreshCw className='size-4' />
					刷新
				</Button>
			</div>

			<input
				ref={fileRef}
				type='file'
				accept='.zip'
				className='hidden'
				onChange={onFile}
			/>

			<div className='rounded-lg border p-4 space-y-2'>
				<div className='flex items-center gap-2 text-sm font-medium'>
					<Package className='size-4' />
					包格式
				</div>
				<Label>技能包</Label>
				<pre className='text-xs bg-muted/40 rounded p-3 overflow-auto'>
{`<code>/SKILL.md            # frontmatter 必须有 name 与 description
<code>/scripts/xxx.py       # 可选
<code>/references/xxx.md    # 可选
<code>/assets/...           # 可选`}
				</pre>
				<Label>插件包</Label>
				<pre className='text-xs bg-muted/40 rounded p-3 overflow-auto'>
{`manifest.json  # {"plugin_code","name","type","entry","config"}`}
				</pre>
			</div>

			{row('技能 Skill', skills, 'skill_code', 'skill')}
			{row('Agent 插件', plugins, 'plugin_code', 'plugin')}
		</div>
	);
}
