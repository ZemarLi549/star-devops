<template>
  <div>
    <el-drawer
      v-model="drawerVisible"
      :destroy-on-close="true"
      size="560px"
      :title="`绑定人员 - ${drawerProps.deptName || ''}`"
    >
      <el-form label-position="top">
        <el-form-item label="选择部门成员">
          <el-select
            v-model="selectedUserIds"
            multiple
            filterable
            remote
            clearable
            collapse-tags
            collapse-tags-tooltip
            :remote-method="searchUser"
            :loading="loading.users"
            placeholder="搜索并选择人员"
            class="!w-full"
          >
            <el-option
              v-for="item in userOptions"
              :key="item.key"
              :label="item.value"
              :value="item.key"
            />
          </el-select>
          <div class="el-form-item-msg">
            部门成员将继承该部门绑定的角色权限
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="drawerVisible = false">取消</el-button>
        <el-button type="primary" :loading="loading.submit" @click="submit"
          >确定</el-button
        >
      </template>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from "vue";
import { ElMessage } from "element-plus";
import departmentApi from "@/apis/usermanage/department";
import userApi from "@/apis/usermanage/user";

interface DrawerProps {
  deptId: number;
  deptName?: string;
}

const props = defineProps({
  authSpaceId: {
    type: Number,
  },
});

const drawerVisible = ref(false);
const drawerProps = ref<DrawerProps>({ deptId: 0, deptName: "" });

const selectedUserIds = ref<string[]>([]);
const userOptions = ref<any[]>([]);

const loading = reactive({
  users: false,
  submit: false,
});

const emit = defineEmits(["save"]);

const searchUser = (query: string) => {
  loading.users = true;
  userApi
    .getUserOption({
      workSpaceId: props.authSpaceId,
      nickName: query,
    })
    .then((res: any) => {
      userOptions.value = res || [];
    })
    .catch((err) => {
      console.log(err);
    })
    .finally(() => {
      loading.users = false;
    });
};

const open = (params: DrawerProps): void => {
  drawerProps.value = params;
  selectedUserIds.value = [];
  searchUser("");
  // 回显已绑定人员
  departmentApi
    .listUser({ deptId: params.deptId, pageNo: 1, pageSize: 1000 })
    .then((res: any) => {
      const records = res?.records || [];
      selectedUserIds.value = records.map((item: any) => String(item.userId));
    })
    .catch((err) => {
      console.log(err);
    });
  drawerVisible.value = true;
};

const submit = () => {
  loading.submit = true;
  departmentApi
    .bindUser({
      deptId: drawerProps.value.deptId,
      userIds: selectedUserIds.value.map((id) => Number(id)),
    })
    .then(() => {
      ElMessage.success("绑定成功");
      emit("save");
      drawerVisible.value = false;
    })
    .catch((err) => {
      console.log(err);
    })
    .finally(() => {
      loading.submit = false;
    });
};

defineExpose({
  open,
});
</script>
<style lang="scss" scoped>
.\!w-full {
  width: 100% !important;
}
.el-form-item-msg {
  font-size: 12px;
  color: #8c8c8c;
  line-height: 20px;
  margin-top: 8px;
}
:deep(.basic-el-drawer__footer) {
  padding-top: 20px;
  border-top: 1px solid #f0f0f0;
}
</style>
