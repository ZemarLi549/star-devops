enum userGroupUrl {
  page = '/sys/user-group/page', // 用户组分页
  detail = '/sys/user-group/detail', // 用户组详情（含成员与角色）
  insert = '/sys/user-group/insert', // 新建
  update = '/sys/user-group/update', // 修改
  delete = '/sys/user-group/delete', // 删除
  assignUser = '/sys/user-group/assign-user', // 加/减成员
  assignRole = '/sys/user-group/assign-role', // 绑定角色
  effectiveRoles = '/sys/user/effective-roles', // 用户的有效角色及来源
  copyPermission = '/sys/user/copy-permission', // 一键复制他人权限
}

export default userGroupUrl
