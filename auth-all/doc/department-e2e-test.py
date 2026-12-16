#!/usr/bin/env python3
"""部门 RBAC 端到端自测脚本（auth-all）

用法：
    # 1) 先启动 auth-all（MySQL 用 auth-all/local-dev-application.yaml，:9004）
    java -jar auth-all.jar --spring.config.location=file:<config.yaml> \
        --spring.cloud.nacos.config.enabled=false \
        --spring.cloud.nacos.discovery.enabled=false \
        --spring.cloud.service-registry.auto-registration.enabled=false

    # 2) 清掉上一次自测残留的数据（见同目录 department-e2e-reset.sh）
    bash doc/department-e2e-reset.sh

    # 3) 跑自测
    python3 doc/department-e2e-test.py http://127.0.0.1:9004/auth "MySQL"
    python3 doc/department-e2e-test.py http://127.0.0.1:9005/auth "Oracle"
    # 也可以直接打全链路（nginx -> KrakenD -> auth-all）
    python3 doc/department-e2e-test.py http://127.0.0.1/auth  "全链路"

覆盖：部门增删改查 / 树形层级 / 人员绑定 / 角色绑定 / 部门继承角色权限 /
      解绑后权限回收 / 删除部门级联 / 分页（MySQL LIMIT 与 Oracle ROWNUM 两种方言）。
"""
import json
import sys
import urllib.request
import urllib.error

BASE = sys.argv[1].rstrip('/')
LABEL = sys.argv[2] if len(sys.argv) > 2 else BASE

PASS = 0
FAIL = 0


def check(name, got, want):
    global PASS, FAIL
    if got == want:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} (期望={want!r} 实际={got!r})")


def req(method, path, token=None, body=None, workspace="1"):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=method)
    r.add_header('Content-Type', 'application/json')
    if token:
        r.add_header('Token', token)
    if workspace:
        r.add_header('Workspace-Id', workspace)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            raw = resp.read().decode()
            try:
                return resp.status, json.loads(raw)
            except Exception:
                return resp.status, raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


def code_of(resp):
    if isinstance(resp, dict):
        return resp.get('code')
    return None


def is_error(resp):
    """兼容两种响应格式：
       成功: {"code":200,"message":"success","data":null}
       失败: {"config":{},"data":{"success":false,"errorCode":"500",...},"status":400}
    """
    if not isinstance(resp, dict):
        return True
    if resp.get('code') is not None:
        return resp.get('code') != 200
    data = resp.get('data')
    if isinstance(data, dict) and 'success' in data:
        return not data.get('success')
    return resp.get('status', 200) != 200


def login(account, password='star@1q2w'):
    _, r = req('POST', '/login', body={'account': account, 'password': password, 'loginMode': 'LOCAL'})
    try:
        return r['data']['tokenInfo']['token']
    except Exception:
        return None


print(f"=================== {LABEL} ({BASE}) ===================")

admin = login('admin')
if not admin:
    print("  [FAIL] admin 登录失败")
    sys.exit(1)
check("admin 登录", True, True)

print("--- 1. 部门增删改查 ---")
# 基线：库里可能已经有正式部门（CMDB 部门树同步过来的），
# 所以断言一律用「相对基线的增量」，不写死绝对值。
_, r = req('GET', '/sys/department/tree?workSpaceId=1', admin)
baseline_tree = len(r.get('data') or [])
_, r = req('POST', '/sys/department/page', admin, {'workSpaceId': 1, 'pageNo': 1, 'pageSize': 100})
baseline_total = (r.get('data') or {}).get('total', 0)

# 自测部门用独立的名字/编码，避免和正式部门重名被拒
DEPT_NAME = 'E2E研发中心'
DEPT_CODE = 'E2E-RD'
SUB_DEPT_NAME = 'E2E前端组'

_, r = req('POST', '/sys/department/insert', admin,
           {'workSpaceId': 1, 'parentId': 0, 'deptName': DEPT_NAME, 'deptCode': DEPT_CODE,
            'remark': '自测部门'})
check("新增部门", code_of(r), 200)


def find_node(nodes, name):
    for n in nodes or []:
        if n.get('deptName') == name:
            return n
        hit = find_node(n.get('child'), name)
        if hit:
            return hit
    return None


_, r = req('GET', '/sys/department/tree?workSpaceId=1', admin)
node = find_node(r.get('data'), DEPT_NAME)
dept_id = node['deptId'] if node else None
check("部门树返回", node.get('deptName') if node else None, DEPT_NAME)
check("部门树含人员数", node.get('userCount') if node else None, 0)

_, r = req('POST', '/sys/department/insert', admin,
           {'workSpaceId': 1, 'parentId': 0, 'deptName': DEPT_NAME})
check("同级重名被拒", is_error(r), True)

_, r = req('POST', '/sys/department/update', admin,
           {'deptId': dept_id, 'workSpaceId': 1, 'parentId': 0, 'deptName': DEPT_NAME + 'A',
            'remark': '改名'})
check("更新部门", code_of(r), 200)
_, r = req('GET', f'/sys/department/detail?deptId={dept_id}', admin)
check("部门详情", r['data']['deptName'], DEPT_NAME + 'A')

print("--- 2. 子部门 ---")
_, r = req('POST', '/sys/department/insert', admin,
           {'workSpaceId': 1, 'parentId': dept_id, 'deptName': SUB_DEPT_NAME})
check("新增子部门", code_of(r), 200)
_, r = req('GET', '/sys/department/tree?workSpaceId=1', admin)
node = find_node(r.get('data'), DEPT_NAME + 'A')
child = (node or {}).get('child') or []
check("树形结构父子关系", child[0]['deptName'] if child else None, SUB_DEPT_NAME)

print("--- 3. 人员绑定 ---")
_, r = req('POST', '/sys/workSpace/user/insertUser', admin,
           {'account': 'deptuser', 'nickName': '部门成员', 'workSpaceIdList': [1], 'identitySource': 'LOCAL'})
check("新建成员(无角色)", code_of(r), 200)

# 查出新成员的用户id（不同库的自增起点不同，不能写死）
_, r = req('POST', '/sys/workSpace/user/page', admin, {'workSpaceId': 1, 'pageNo': 1, 'pageSize': 50})
dept_user_id = None
for rec in (r.get('data') or {}).get('records', []):
    if rec.get('account') == 'deptuser':
        dept_user_id = rec['userId']
check("查到新成员userId", dept_user_id is not None, True)

utoken = login('deptuser')
check("成员登录(口令散列兼容)", utoken is not None, True)

if utoken:
    _, r = req('POST', '/sys/workSpace/user/page', utoken, {'workSpaceId': 1, 'pageNo': 1, 'pageSize': 10})
    check("绑定前无权限(被拒)", is_error(r), True)

_, r = req('POST', '/sys/department/bindUser', admin, {'deptId': dept_id, 'userIds': [dept_user_id]})
check("绑定人员到部门", code_of(r), 200)
_, r = req('POST', '/sys/department/listUser', admin, {'deptId': dept_id, 'pageNo': 1, 'pageSize': 10})
check("部门成员列表", r['data']['records'][0]['account'], 'deptuser')

print("--- 4. 角色绑定 (权限继承) ---")
_, r = req('POST', '/sys/department/bindRole', admin, {'deptId': dept_id, 'roleIds': [3]})
check("绑定角色到部门", code_of(r), 200)
_, r = req('GET', f'/sys/department/listRole?deptId={dept_id}', admin)
check("部门角色列表", r['data'][0]['roleName'], '管理员')

utoken = login('deptuser')
_, r = req('POST', '/sys/workSpace/user/page', utoken, {'workSpaceId': 1, 'pageNo': 1, 'pageSize': 10})
check("绑定后部门继承权限(可访问)", code_of(r), 200)

print("--- 5. 菜单继承 ---")
_, r = req('GET', '/menu', utoken)
check("菜单树含部门管理入口", 'usermanage/space/department' in json.dumps(r, ensure_ascii=False), True)

print("--- 6. 分页 (Oracle ROWNUM / MySQL LIMIT) ---")
_, r = req('POST', '/sys/department/page', admin, {'workSpaceId': 1, 'pageNo': 1, 'pageSize': 10})
check("部门分页 total", r['data']['total'], baseline_total + 2)
_, r = req('POST', '/sys/workSpace/user/page', admin, {'workSpaceId': 1, 'pageNo': 1, 'pageSize': 2})
check("用户分页 records 数", len(r['data']['records']), 2)
check("用户分页 total >= records", r['data']['total'] >= 2, True)

print("--- 7. 解绑后权限回收 ---")
_, r = req('POST', '/sys/department/bindRole', admin, {'deptId': dept_id, 'roleIds': []})
check("解绑部门角色", code_of(r), 200)
utoken = login('deptuser')
_, r = req('POST', '/sys/workSpace/user/page', utoken, {'workSpaceId': 1, 'pageNo': 1, 'pageSize': 10})
check("解绑后权限回收(被拒)", is_error(r), True)

print("--- 8. 删除部门级联 ---")
_, r = req('POST', '/sys/department/delete', admin, {'deptId': dept_id})
check("删除部门(含子部门)", code_of(r), 200)
_, r = req('GET', '/sys/department/tree?workSpaceId=1', admin)
check("删除后部门树回到基线", len(r['data']), baseline_tree)

print()
print(f"### {LABEL} 结果: PASS={PASS} FAIL={FAIL}")
sys.exit(1 if FAIL else 0)
