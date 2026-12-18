import Request from '@/config/axios/Request'
import userGroupUrl from './userGroupUrl'

const domain = '/auth'

/**
 * 用户组（横向组织：组上绑角色，成员入组即得权限）
 *
 * 权限来源优先级：用户组(1) > 部门继承(2) > 直接绑定(3)，三者取并集。
 */
class UserGroupApi extends Request {
  getUserGroupList(data) {
    return this.request({
      url: domain + userGroupUrl.page,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  getUserGroupDetail(params) {
    return this.request({
      url: domain + userGroupUrl.detail,
      method: 'GET',
      globalLoading: false,
      params,
    })
  }
  addUserGroup(data) {
    return this.request({
      url: domain + userGroupUrl.insert,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  editUserGroup(data) {
    return this.request({
      url: domain + userGroupUrl.update,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  delUserGroup(params) {
    return this.request({
      url: domain + userGroupUrl.delete,
      method: 'POST',
      globalLoading: false,
      params,
    })
  }
  assignUser(data) {
    return this.request({
      url: domain + userGroupUrl.assignUser,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  assignRole(data) {
    return this.request({
      url: domain + userGroupUrl.assignRole,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  /** 用户的有效角色及其来源（用户组/部门/直接绑定） */
  getEffectiveRoles(params) {
    return this.request({
      url: domain + userGroupUrl.effectiveRoles,
      method: 'GET',
      globalLoading: false,
      params,
    })
  }
  /** 一键复制他人权限 */
  copyPermission(data) {
    return this.request({
      url: domain + userGroupUrl.copyPermission,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
}

export default new UserGroupApi()
