<template>
  <ChildLayout>
    <div class="content">
      <div class="top">
        <el-input
          v-model="searchContent"
          class="search-input"
          placeholder="请输入部门名称"
          :prefix-icon="Search"
          @input="search"
        />
        <div class="btn">
          <el-button type="primary" @click="addDepartment">新增部门</el-button>
        </div>
      </div>
      <el-table
        :data="tableData"
        v-if="tableData"
        v-loading="loading"
        style="width: 100%"
        row-key="deptId"
        :tree-props="{ children: 'child' }"
        default-expand-all
      >
        <template #empty><Empty /></template>
        <el-table-column prop="deptName" label="部门名称" show-overflow-tooltip>
          <template #default="scope">
            <div class="table-text" @click="goDetail(scope.row)">
              {{ scope.row.deptName }}
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="deptCode" label="部门编码" show-overflow-tooltip>
          <template #default="scope">{{ scope.row.deptCode || "-" }}</template>
        </el-table-column>
        <el-table-column prop="remark" label="描述" show-overflow-tooltip>
          <template #default="scope">{{ scope.row.remark || "-" }}</template>
        </el-table-column>
        <el-table-column prop="userCount" label="人员数量" width="100" />
        <el-table-column prop="roleCount" label="角色数量" width="100" />
        <el-table-column fixed="right" label="操作" width="260">
          <template #default="scope">
            <el-button link type="primary" @click="openMember(scope.row)"
              >绑定人员</el-button
            >
            <el-button link type="primary" @click="openRole(scope.row)"
              >绑定角色</el-button
            >
            <el-button link type="primary" @click="handleEdit(scope.row)"
              >编辑</el-button
            >
            <el-button link type="primary" @click="delDepartment(scope.row)"
              >删除</el-button
            >
          </template>
        </el-table-column>
      </el-table>
    </div>
  </ChildLayout>
  <EditDrawer ref="editDrawer" @save="refreshList" :authSpaceId="authSpaceId" />
  <MemberDrawer ref="memberDrawer" @save="refreshList" />
  <RoleDrawer ref="roleDrawer" @save="refreshList" />
</template>

<script lang="ts" setup>
import { ref, onMounted, watch } from "vue";
import ChildLayout from "../ChildLayout.vue";
import { Search } from "@element-plus/icons-vue";
import EditDrawer from "./components/editDrawer.vue";
import MemberDrawer from "./components/memberDrawer.vue";
import RoleDrawer from "./components/roleDrawer.vue";
import departmentApi from "@/apis/usermanage/department";
import { ElMessageBox, ElMessage } from "element-plus";
import { useDebounceFn } from "@vueuse/core";
import { useAuthStore } from "@/stores/modules/authStore";
import Empty from "@/components/empty/TableEmpty.vue";

const authStore = useAuthStore();
const authSpaceId = ref(authStore.$state.authSpaceId);

const searchContent = ref("");
const editDrawer = ref(null);
const memberDrawer = ref(null);
const roleDrawer = ref(null);
const tableData = ref([]);
const loading = ref(false);

// 获取部门树
const getDepartmentTree = () => {
  loading.value = true;
  departmentApi
    .getDepartmentTree({ workSpaceId: authSpaceId.value })
    .then((res) => {
      tableData.value = res || [];
    })
    .catch((err) => {
      console.log(err);
    })
    .finally(() => {
      loading.value = false;
    });
};

// 新增部门
const addDepartment = () => {
  editDrawer?.value.open({ title: "新增部门" });
};

const handleEdit = (row) => {
  editDrawer?.value.open({ title: "编辑部门", rowData: row });
};

const goDetail = (row) => {
  editDrawer?.value.open({ title: "部门详情", rowData: row, detail: true });
};

// 绑定人员
const openMember = (row) => {
  memberDrawer?.value.open({ deptId: row.deptId, deptName: row.deptName });
};

// 绑定角色
const openRole = (row) => {
  roleDrawer?.value.open({ deptId: row.deptId, deptName: row.deptName });
};

const refreshList = () => {
  getDepartmentTree();
};

// 删除部门
const delDepartment = async (row) => {
  await ElMessageBox.confirm(
    `删除后不可恢复，确认删除部门${row.deptName}吗？`,
    "提示",
    {
      type: "warning",
      autofocus: false,
      center: true,
      beforeClose: (action, instance, done) => {
        if (action === "confirm") {
          instance.confirmButtonLoading = true;
          departmentApi
            .delDepartment({ deptId: row.deptId })
            .then(() => {
              done();
              ElMessage.success("删除成功");
              refreshList();
            })
            .finally(() => {
              instance.confirmButtonLoading = false;
            });
        } else {
          done();
        }
      },
    }
  ).catch(() => {});
};

const search = useDebounceFn(refreshList, 200);

onMounted(() => {
  if (authSpaceId.value) {
    getDepartmentTree();
  }
});

watch(
  () => authStore.$state.authSpaceId,
  () => {
    authSpaceId.value = authStore.$state.authSpaceId;
    setTimeout(() => {
      refreshList();
    }, 0);
  },
  {
    deep: true,
  }
);
</script>
<style scoped lang="scss">
.content {
  margin: 16px;
  background-color: #fff;
  padding: 24px;
  width: 0;
  flex: 1;
  border-radius: 4px;
  box-shadow: 0px 2px 4px 0px #e5e5e5;
  overflow: auto;
  .top {
    display: flex;
    justify-content: space-between;
    margin-bottom: 16px;
    .search-input {
      width: 240px;
    }
    .btn {
      display: flex;
    }
  }
  .table-text {
    color: #262626;
    cursor: pointer;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}
</style>
