enum departmentUrl {
  addDepartment = '/sys/department/insert', // 新增部门
  editDepartment = '/sys/department/update', // 编辑部门
  delDepartment = '/sys/department/delete', // 删除部门
  getDepartmentList = '/sys/department/page', // 部门列表
  getDepartmentDetail = '/sys/department/detail', // 部门详情
  getDepartmentTree = '/sys/department/tree', // 部门树
  bindUser = '/sys/department/bindUser', // 绑定人员
  listUser = '/sys/department/listUser', // 部门成员列表
  bindRole = '/sys/department/bindRole', // 绑定角色
  listRole = '/sys/department/listRole', // 部门角色列表
  listByUser = '/sys/department/listByUser', // 用户所属部门
}

export default departmentUrl
