<template>
  <div>
    <el-drawer
      v-model="drawerVisible"
      :destroy-on-close="true"
      size="560px"
      :title="`绑定角色 - ${drawerProps.deptName || ''}`"
    >
      <el-form label-position="top">
        <el-form-item label="选择部门角色">
          <el-select
            v-model="selectedRoleIds"
            multiple
            filterable
            clearable
            collapse-tags
            collapse-tags-tooltip
            placeholder="请选择角色"
            class="!w-full"
          >
            <el-option
              v-for="item in roleOptions"
              :key="item.key"
              :label="item.value"
              :value="item.key"
            />
          </el-select>
          <div class="el-form-item-msg">
            部门内所有成员将继承所选角色的菜单与接口权限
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
import roleApi from "@/apis/usermanage/role";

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

const selectedRoleIds = ref<string[]>([]);
const roleOptions = ref<any[]>([]);

const loading = reactive({
  submit: false,
});

const emit = defineEmits(["save"]);

const open = (params: DrawerProps): void => {
  drawerProps.value = params;
  selectedRoleIds.value = [];
  // 空间下所有角色
  roleApi
    .getRoleList({ workSpaceId: props.authSpaceId })
    .then((res: any) => {
      roleOptions.value = res || [];
    })
    .catch((err) => {
      console.log(err);
    });
  // 回显已绑定角色
  departmentApi
    .listRole({ deptId: params.deptId })
    .then((res: any) => {
      selectedRoleIds.value = (res || []).map((item: any) => String(item.roleId));
    })
    .catch((err) => {
      console.log(err);
    });
  drawerVisible.value = true;
};

const submit = () => {
  loading.submit = true;
  departmentApi
    .bindRole({
      deptId: drawerProps.value.deptId,
      roleIds: selectedRoleIds.value.map((id) => Number(id)),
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
