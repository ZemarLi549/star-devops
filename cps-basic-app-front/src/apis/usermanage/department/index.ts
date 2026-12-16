import Request from '@/config/axios/Request'
import departmentUrl from './departmentUrl'

const domain = '/auth'

class DepartmentApi extends Request {
  getDepartmentList(data) {
    return this.request({
      url: domain + departmentUrl.getDepartmentList,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  getDepartmentTree(params) {
    return this.request({
      url: domain + departmentUrl.getDepartmentTree,
      method: 'GET',
      globalLoading: false,
      params,
    })
  }
  getDepartmentDetail(params) {
    return this.request({
      url: domain + departmentUrl.getDepartmentDetail,
      method: 'GET',
      globalLoading: false,
      params,
    })
  }
  addDepartment(data) {
    return this.request({
      url: domain + departmentUrl.addDepartment,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  editDepartment(data) {
    return this.request({
      url: domain + departmentUrl.editDepartment,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  delDepartment(data) {
    return this.request({
      url: domain + departmentUrl.delDepartment,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  bindUser(data) {
    return this.request({
      url: domain + departmentUrl.bindUser,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  listUser(data) {
    return this.request({
      url: domain + departmentUrl.listUser,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  bindRole(data) {
    return this.request({
      url: domain + departmentUrl.bindRole,
      method: 'POST',
      globalLoading: false,
      data,
    })
  }
  listRole(params) {
    return this.request({
      url: domain + departmentUrl.listRole,
      method: 'GET',
      globalLoading: false,
      params,
    })
  }
  listByUser(params) {
    return this.request({
      url: domain + departmentUrl.listByUser,
      method: 'GET',
      globalLoading: false,
      params,
    })
  }
}

export default new DepartmentApi({
  baseURL: '/'
})
