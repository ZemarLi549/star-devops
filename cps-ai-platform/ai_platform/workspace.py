# -*- coding: utf-8 -*-
"""AgentScope 工作区的物化。

工作区是 AgentScope 运行时的产物，归属 AI 底座：

    workspace/skills/<code>/SKILL.md   来自 cmdb_skill（AI 能力域）
    workspace/tools.json                来自 cmdb_mcp_server（AI 能力域）
    workspace/knowledge/KNOWLEDGE.md   来自 CMDB 域的领域知识（资源/关系类型）

物化是幂等的：每次都按库里的现状重写一遍。
"""
import json
import os
import shutil
import tempfile
import contextlib

try:
    import fcntl
except ImportError:      # pragma: no cover - Windows 没有 flock
    fcntl = None


def workspace_dir(app_config):
    """工作区目录。

    配置为空时回落到 <service>/workspace —— 不能回落到 skills/，
    那是技能的**源头文件目录**，会被物化过程覆盖。

    多实例部署时这个目录要挂**共享存储**（NFS）：技能目录、MCP 配置、
    ReMe 记忆三台机器必须看到同一份。
    """
    configured = (app_config.get("ai", {}) or {}).get("workspace") or ""
    if configured.strip():
        return configured.strip()
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "workspace")


# ---------------------------------------------------------------------------
# 多实例（共用 NAS 工作区）需要的两个基本功
#
# 物化会**重建** skills/<code>/ 并覆盖写 tools.json。多副本共用一份工作区时，
#   - 直接 open(...,"w") 覆盖写 → 另一个实例正好读到半截 JSON → MCP 工具加载失败；
#   - shutil.rmtree(dir) 再重建 → 另一个实例正好去读 → file not found；
#   - 两个实例同时物化 → 互相覆盖。
# 所以：写文件一律「临时文件 + os.replace」原子替换（POSIX/NFS 都原子），
# 目录只做增删不整体重建，再用 flock 把同一份工作区的物化串行化。
# ---------------------------------------------------------------------------


def atomic_write(path, data, binary=False):
    """原子写文件：先写同目录临时文件，再 rename 覆盖。

    os.replace 在同一文件系统内是原子的（NFS 也一样），
    读方要么看到旧内容，要么看到新内容，不会看到半截。
    """
    d = os.path.dirname(path) or "."
    os.makedirs(d, exist_ok=True)
    # mkstemp 建出来是 0600；保持原文件的权限（没有就用 0644）——
    # 否则多实例下不同用户互相读不到文件
    try:
        mode = os.stat(path).st_mode & 0o777
    except OSError:
        mode = 0o644
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=".part")
    try:
        os.chmod(tmp, mode)
        if binary:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
        else:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


@contextlib.contextmanager
def workspace_lock(ws):
    """同一份工作区的物化互斥锁（跨实例）。

    锁文件放在共享目录里，用 flock 加锁；文件系统不支持 flock 时退化为不加锁
    （单实例场景没有影响，多实例则由「原子写」兜底）。
    """
    os.makedirs(ws, exist_ok=True)
    path = os.path.join(ws, ".materialize.lock")
    fh = open(path, "a+")
    locked = False
    if fcntl is not None:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            locked = True
        except (OSError, IOError):
            locked = False
    try:
        yield
    finally:
        if locked:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        fh.close()


def sync_dir_files(src_dir, dst_dir):
    """把 src_dir 里的文件原子地同步到 dst_dir，并删掉 dst_dir 里多余的。

    **不删目录本身** —— 整体 rmtree+重建会让另一个实例正好去读而读不到。
    """
    os.makedirs(dst_dir, exist_ok=True)
    keep = set()
    for root, _dirs, files in os.walk(src_dir):
        rel_root = os.path.relpath(root, src_dir)
        for f in files:
            s = os.path.join(root, f)
            rel = f if rel_root == "." else os.path.join(rel_root, f)
            with open(s, "rb") as fh:
                atomic_write(os.path.join(dst_dir, rel), fh.read(), binary=True)
            keep.add(rel)
    # 目标里多余的（技能下线后遗留的 scripts/ references/ 等）
    for root, _dirs, files in os.walk(dst_dir, topdown=False):
        for f in files:
            p = os.path.join(root, f)
            if os.path.relpath(p, dst_dir) not in keep:
                try:
                    os.remove(p)
                except OSError:
                    pass
        if root != dst_dir:
            try:
                os.rmdir(root)
            except OSError:
                pass


def materialize(app_config, conn, domain_knowledge=None):
    """按库里的现状重建工作区，返回工作区摘要。

    多副本共用同一份工作区（NAS）时，整段流程在 flock 锁里跑，
    并且所有写入都是原子的 —— 见上面 atomic_write / workspace_lock 的说明。
    """
    ws = workspace_dir(app_config)
    skills_dir = os.path.join(ws, "skills")
    knowledge_dir = os.path.join(ws, "knowledge")
    os.makedirs(skills_dir, exist_ok=True)
    os.makedirs(knowledge_dir, exist_ok=True)

    with workspace_lock(ws):
        # 1) 技能：cmdb_skill -> skills/<code>/
        #    有导入的 zip 包就解包（支持 scripts/ references/ assets/ 等多文件），
        #    没有就只写 SKILL.md（数据库里存的正文）
        packages_dir = os.path.join(ws, "packages")
        rows = _rows(conn, "SELECT skill_code, name, description, content_md, status "
                            "FROM cmdb_skill")
        alive = set()
        for r in rows:
            if r["status"] != "enabled":
                continue
            code = r["skill_code"]
            alive.add(code)
            d = os.path.join(skills_dir, code)
            # 不 rmtree 重建：重建期间别的实例正好去读就会 file not found。
            # 改成「原地同步文件」，目录一直在，读方不会扑空。
            os.makedirs(d, exist_ok=True)
            pkg = os.path.join(packages_dir, "skill-%s.zip" % code)
            if os.path.exists(pkg):
                tmp_dir = tempfile.mkdtemp(dir=skills_dir, prefix=".tmp-skill-")
                try:
                    _extract_skill_package(pkg, tmp_dir)
                    sync_dir_files(tmp_dir, d)
                    continue
                except Exception as e:
                    print("技能包解包失败（回退到只写 SKILL.md）: %s" % e)
                finally:
                    shutil.rmtree(tmp_dir, ignore_errors=True)
            body = _read_text(r["content_md"]) or ""
            # frontmatter 用 yaml 风格，name/description 必填
            front = "---\nname: %s\ndescription: %s\n---\n\n" % (
                code, r["description"] or r["name"] or "")
            atomic_write(os.path.join(d, "SKILL.md"), front + body)
        # 清掉已下线/删除的技能目录
        # 注意：技能目录里可能有子目录（scripts/ references/ assets/），
        # 必须整棵删（shutil.rmtree），只 os.remove 文件会报 IsADirectoryError，
        # 连带把整个物化流程打断。
        for name in os.listdir(skills_dir):
            target = os.path.join(skills_dir, name)
            if os.path.isdir(target) and name not in alive and not name.startswith(".tmp-"):
                shutil.rmtree(target, ignore_errors=True)

        # 2) MCP 配置：cmdb_mcp_server -> tools.json
        mcp_rows = _rows(conn, "SELECT mcp_code, name, transport, url, command, args, "
                               "enabled_tools, status FROM cmdb_mcp_server")
        servers = {}
        for r in mcp_rows:
            if r["status"] != "enabled":
                continue
            # MCPClient 的 name 必须是 [a-zA-Z0-9_-]（LLM 提供方会拒绝非 ASCII），
            # 所以用编码做客户端名，展示名另存
            entry = {"name": _safe_name(r["mcp_code"]),
                     "displayName": r["name"] or r["mcp_code"]}
            if (r["transport"] or "").lower() == "stdio":
                entry["command"] = r["command"]
                entry["args"] = _parse_json(r["args"]) or []
                entry["transport"] = "stdio"
            else:
                entry["url"] = r["url"]
                entry["transport"] = r["transport"] or "streamableHttp"
            enabled = _parse_json(r["enabled_tools"])
            if enabled:
                entry["enabled_tools"] = enabled
            servers[r["mcp_code"]] = entry
        atomic_write(
            os.path.join(ws, "tools.json"),
            json.dumps({"mcpServers": servers}, ensure_ascii=False, indent=2),
        )

        # 3) 领域知识：来自 CMDB 域
        if domain_knowledge is None:
            domain_knowledge = {}
        types = domain_knowledge.get("types") or []
        rels = domain_knowledge.get("relations") or []
        lines = ["# 领域知识", "", "## 资源类型", ""]
        for t in types:
            lines.append("- `%s` %s" % (t.get("type_code"), t.get("type_name")))
        lines += ["", "## 关系类型", ""]
        for r in rels:
            lines.append("- `%s` %s" % (r.get("rel_code"), r.get("rel_name")))
        atomic_write(os.path.join(knowledge_dir, "KNOWLEDGE.md"), "\n".join(lines) + "\n")

    return {
        "workspace": ws,
        "skills": sorted(alive),
        "tools": os.path.join(ws, "tools.json"),
        "knowledge": os.path.join(knowledge_dir, "KNOWLEDGE.md"),
        "mcpServers": sorted(servers.keys()),
    }


def _extract_skill_package(pkg_path, dest_dir):
    """把技能包解开到技能目录。

    包结构：``<code>/SKILL.md`` + 可选的 ``<code>/scripts|references|assets/...``。
    解出来时把 ``<code>/`` 这一层去掉，技能目录本身就是根。
    """
    import zipfile

    with zipfile.ZipFile(pkg_path) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        skill_files = sorted([n for n in names if n.lower().endswith("skill.md")], key=len)
        if not skill_files:
            raise ValueError("包里没有 SKILL.md")
        root = skill_files[0].rsplit("/", 1)[0] if "/" in skill_files[0] else ""
        prefix = (root + "/") if root else ""
        for name in names:
            rel = name[len(prefix):] if prefix and name.startswith(prefix) else name
            if not rel or rel.startswith("/") or ".." in rel.split("/"):
                continue
            target = os.path.join(dest_dir, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(name) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
    return True


# ------------------------------------------------------------------ 小工具

def _safe_name(code):
    """把名字规整成 [a-zA-Z0-9_-]。"""
    out = "".join(ch if (ch.isalnum() and ch.isascii()) or ch in "-_" else "_"
                  for ch in (code or "mcp"))
    return out or "mcp"

def _rows(conn, sql, params=()):
    """统一走 repository 的实现：PG 返回 dict（按列名取），MySQL 返回 dict。

    这里原来自己写了一份只返回 tuple 的版本 —— 从 MySQL 迁到 PG 之后
    下游按列名取值就全部炸了（tuple indices must be integers or slices）。
    """
    from ai_platform import repository as repo
    return repo._rows(conn, sql, params)


def _read_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if hasattr(value, "read"):
        try:
            value = value.read()
        except Exception:
            return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "ignore")
    return str(value)


def _parse_json(value):
    if not value:
        return {}
    if isinstance(value, (dict, list)):
        return value
    if hasattr(value, "read"):
        try:
            value = value.read()
        except Exception:
            return {}
    if isinstance(value, bytes):
        value = value.decode("utf-8", "ignore")
    try:
        return json.loads(value)
    except Exception:
        return {}
