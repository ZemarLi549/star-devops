<template>
  <ChildLayout>
    <div class="content">
      <div class="top">
        <el-input
          v-model="searchContent"
          class="search-input"
          placeholder="请输入用户组"
          :prefix-icon="Search"
          @input="search"
        />
        <div class="btn">
          <el-button type="primary" @click="openDialog()">新增用户组</el-button>
        </div>
      </div>

      <el-table :data="tableData" v-loading="loading" style="width: 100%">
        <template #empty><Empty /></template>
        <el-table-column fixed prop="groupName" label="用户组" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="group-name">
              <span class="group-code">{{ row.groupCode }}</span>
              <span>{{ row.groupName }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="!row.roleNames || !row.roleNames.length" class="text-gray-400">未绑定</span>
            <el-tag
              v-for="r in row.roleNames"
              :key="r"
              size="small"
              type="info"
              class="mr4"
            >{{ r }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="userCount" label="成员数" width="90" />
        <el-table-column prop="remark" label="描述" show-overflow-tooltip />
        <el-table-column prop="createTime" label="创建时间" width="180" />
        <el-table-column fixed="right" label="操作" width="140">
          <template #default="{ row }">
            <el-button type="primary" link @click="openDialog(row)">编辑</el-button>
            <el-button type="danger" link @click="delGroup(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        class="pagination"
        background
        layout="total, sizes, prev, pager, next"
        :total="total"
        :current-page="pageNo"
        :page-size="pageSize"
        :page-sizes="[10, 20, 50, 100]"
        @size-change="handleSizeChange"
        @current-change="handleCurrentChange"
      />
    </div>

    <!-- 新建 / 编辑 -->
    <el-dialog v-model="dialogVisible" :title="form.groupId ? '编辑用户组' : '新增用户组'" width="560px">
      <el-form :model="form" label-width="90px">
        <el-form-item label="组编码">
          <el-input v-model="form.groupCode" :disabled="!!form.groupId" placeholder="唯一标识，如 ops-team" />
        </el-form-item>
        <el-form-item label="组名称">
          <el-input v-model="form.groupName" placeholder="如 运维一组" />
        </el-form-item>
        <el-form-item label="成员">
          <el-select v-model="form.userIds" multiple filterable placeholder="选择成员" style="width: 100%">
            <el-option v-for="u in userOptions" :key="u.userId" :label="u.account" :value="u.userId" />
          </el-select>
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="form.roleIds" multiple filterable placeholder="选择角色（入组即得）" style="width: 100%">
            <el-option v-for="r in roleOptions" :key="r.roleId" :label="r.roleName" :value="r.roleId" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.remark" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">确定</el-button>
      </template>
    </el-dialog>
  </ChildLayout>
</template>

<script lang="ts" setup>
import { ref, reactive, onMounted } from "vue";
import ChildLayout from "../ChildLayout.vue";
import { Search } from "@element-plus/icons-vue";
import { ElMessageBox, ElMessage } from "element-plus";
import { useDebounceFn } from "@vueuse/core";
import userGroupApi from "@/apis/usermanage/userGroup";
import roleApi from "@/apis/usermanage/role";
import userApi from "@/apis/usermanage/user";
import Empty from "@/components/empty/TableEmpty.vue";

const searchContent = ref("");
const tableData = ref<any[]>([]);
const loading = ref(false);
const pageNo = ref(1);
const pageSize = ref(10);
const total = ref(0);

const dialogVisible = ref(false);
const saving = ref(false);
const form = reactive<any>({
  groupId: undefined,
  groupCode: "",
  groupName: "",
  remark: "",
  userIds: [] as number[],
  roleIds: [] as number[],
});

/** 成员下拉 / 角色下拉 */
const userOptions = ref<any[]>([]);
const roleOptions = ref<any[]>([]);

const getUserGroupList = () => {
  loading.value = true;
  userGroupApi
    .getUserGroupList({
      groupName: searchContent.value,
      pageNo: pageNo.value,
      pageSize: pageSize.value,
    })
    .then((res: any) => {
      tableData.value = res?.records || [];
      total.value = res?.total || 0;
    })
    .catch((err) => {
      console.log(err);
    })
    .finally(() => {
      loading.value = false;
    });
};

const search = useDebounceFn(() => {
  pageNo.value = 1;
  getUserGroupList();
}, 300);

const handleSizeChange = (val: number) => {
  pageSize.value = val;
  pageNo.value = 1;
  getUserGroupList();
};
const handleCurrentChange = (val: number) => {
  pageNo.value = val;
  getUserGroupList();
};

/** 加载下拉数据（成员 + 角色） */
const loadOptions = () => {
  userApi.getUserOption({}).then((res: any) => {
    const list = Array.isArray(res) ? res : res?.records || [];
    userOptions.value = list.map((u: any) => ({
      userId: u.userId ?? u.id ?? u.value,
      account: u.account ?? u.label ?? u.name,
    }));
  }).catch(() => {
    userOptions.value = [];
  });
  roleApi.getRoleList({ pageNo: 1, pageSize: 200 }).then((res: any) => {
    roleOptions.value = res?.records || [];
  }).catch(() => {
    roleOptions.value = [];
  });
};

/** 打开弹窗（不传 row = 新建） */
const openDialog = (row?: any) => {
  form.groupId = undefined;
  form.groupCode = "";
  form.groupName = "";
  form.remark = "";
  form.userIds = [];
  form.roleIds = [];
  if (row) {
    form.groupId = row.groupId;
    form.groupCode = row.groupCode;
    form.groupName = row.groupName;
    form.remark = row.remark || "";
    userGroupApi.getUserGroupDetail({ groupId: row.groupId }).then((res: any) => {
      form.userIds = res?.userIds || [];
      form.roleIds = res?.roleIds || [];
    }).catch(() => undefined);
  }
  dialogVisible.value = true;
};

const save = () => {
  if (!form.groupName) {
    ElMessage.warning("请填写用户组名称");
    return;
  }
  saving.value = true;
  const req = form.groupId
    ? userGroupApi.editUserGroup({ ...form })
    : userGroupApi.addUserGroup({ ...form });
  req
    .then(() => {
      ElMessage.success("保存成功");
      dialogVisible.value = false;
      getUserGroupList();
    })
    .catch((err) => {
      console.log(err);
    })
    .finally(() => {
      saving.value = false;
    });
};

const delGroup = async (row: any) => {
  await ElMessageBox.confirm(
    `删除后不可恢复，确认删除用户组「${row.groupName}」吗？`,
    "提示",
    { type: "warning", center: true }
  );
  userGroupApi
    .delUserGroup({ groupId: row.groupId })
    .then(() => {
      ElMessage.success("删除成功");
      getUserGroupList();
    })
    .catch((err) => {
      console.log(err);
    });
};

onMounted(() => {
  getUserGroupList();
  loadOptions();
});
</script>

<style lang="scss" scoped>
.group-name {
  display: flex;
  align-items: center;
  gap: 8px;
}

.group-code {
  font-family: "SFMono-Regular", Consolas, monospace;
  font-size: 12px;
  color: #98a4b3;
  background: #f2f5fa;
  border-radius: 4px;
  padding: 1px 6px;
}

.mr4 {
  margin-right: 4px;
}

.text-gray-400 {
  color: #bfbfbf;
}
</style>
