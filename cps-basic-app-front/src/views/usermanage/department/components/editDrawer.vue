<template>
  <div>
    <el-drawer
      v-model="drawerVisible"
      :destroy-on-close="true"
      size="600px"
      :title="drawerProps.title"
    >
      <el-form
        ref="ruleFormRef"
        :model="ruleForm"
        :rules="rules"
        label-width="90px"
        label-position="top"
      >
        <el-form-item label="上级部门" prop="parentId">
          <el-tree-select
            v-model="ruleForm.parentId"
            :data="parentOptions"
            :props="{ label: 'deptName', children: 'child' }"
            node-key="deptId"
            value-key="deptId"
            check-strictly
            :disabled="readonly"
            placeholder="不选则为顶级部门"
            clearable
            class="!w-full"
          />
        </el-form-item>
        <el-form-item label="部门名称" prop="deptName">
          <el-input
            v-model.trim="ruleForm.deptName"
            placeholder="请输入部门名称"
            clearable
            :maxlength="100"
            :disabled="readonly"
          />
        </el-form-item>
        <el-form-item label="部门编码" prop="deptCode">
          <el-input
            v-model.trim="ruleForm.deptCode"
            placeholder="请输入部门编码"
            clearable
            :maxlength="100"
            :disabled="readonly"
          />
        </el-form-item>
        <el-form-item label="部门描述" prop="remark">
          <el-input
            v-model.trim="ruleForm.remark"
            type="textarea"
            placeholder="请输入部门描述"
            clearable
            :rows="2"
            :maxlength="200"
            :show-word-limit="true"
            :disabled="readonly"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="drawerVisible = false">取消</el-button>
        <el-button
          type="primary"
          :loading="loading.submit"
          @click="submitForm(ruleFormRef)"
          v-if="!readonly"
          >确定</el-button
        >
        <el-button
          type="primary"
          @click="startEdit"
          v-if="readonly"
          >编辑</el-button
        >
      </template>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from "vue";
import { ElMessage, FormInstance, FormRules } from "element-plus";
import departmentApi from "@/apis/usermanage/department";

interface DrawerProps {
  title: string;
  rowData?: any;
  detail?: boolean;
}

const props = defineProps({
  authSpaceId: {
    type: Number,
  },
});

const drawerVisible = ref(false);
const drawerProps = ref<DrawerProps>({
  title: "",
  rowData: null,
});

const readonly = ref(false);
const ruleFormRef = ref<FormInstance>();

const initData = {
  deptId: undefined as number | undefined,
  workSpaceId: undefined as number | undefined,
  parentId: 0,
  deptName: "",
  deptCode: "",
  remark: "",
};
const ruleForm = ref(JSON.parse(JSON.stringify(initData)));

const rules = reactive<FormRules>({
  deptName: [{ required: true, message: "请输入部门名称", trigger: "blur" }],
});

const loading = reactive({
  submit: false,
});

const emit = defineEmits(["save"]);

// 上级部门选项（排除自身及自己的下级）
const parentOptions = ref<any[]>([]);
const loadParentOptions = () => {
  departmentApi
    .getDepartmentTree({ workSpaceId: props.authSpaceId })
    .then((res) => {
      const tree = res || [];
      if (ruleForm.value.deptId) {
        const excluded = new Set<number>();
        const walk = (nodes: any[]) => {
          nodes.forEach((node) => {
            if (node.deptId === ruleForm.value.deptId) {
              excluded.add(node.deptId);
              walk(node.child || []);
            }
          });
        };
        walk(tree);
        const filter = (nodes: any[]): any[] =>
          nodes
            .filter((node) => !excluded.has(node.deptId))
            .map((node) => ({ ...node, child: filter(node.child || []) }));
        parentOptions.value = filter(tree);
      } else {
        parentOptions.value = tree;
      }
    })
    .catch((err) => {
      console.log(err);
    });
};

const open = (params: DrawerProps): void => {
  drawerProps.value = params;
  readonly.value = false;
  ruleForm.value = JSON.parse(JSON.stringify(params.rowData || initData));
  if (!params.rowData) {
    ruleForm.value = JSON.parse(JSON.stringify(initData));
    ruleForm.value.parentId = 0;
  }
  loadParentOptions();
  drawerVisible.value = true;
};

const submitForm = async (formEl: FormInstance | undefined) => {
  if (!formEl) return;
  await formEl.validate((valid) => {
    if (!valid) return;
    if (ruleForm.value.deptId) {
      handleEdit();
    } else {
      handleAdd();
    }
  });
};

const handleAdd = () => {
  loading.submit = true;
  departmentApi
    .addDepartment({
      ...ruleForm.value,
      workSpaceId: props.authSpaceId,
    })
    .then(() => {
      ElMessage.success("添加成功");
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

const handleEdit = () => {
  loading.submit = true;
  departmentApi
    .editDepartment({
      ...ruleForm.value,
      workSpaceId: props.authSpaceId,
    })
    .then(() => {
      ElMessage.success("编辑成功");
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

const startEdit = () => {
  readonly.value = false;
};

defineExpose({
  open,
});
</script>
<style lang="scss" scoped>
.\!w-full {
  width: 100% !important;
}
:deep(.basic-el-drawer__footer) {
  padding-top: 20px;
  border-top: 1px solid #f0f0f0;
}
</style>
