<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ShieldCheck, Plus, Trash2, Edit } from 'lucide-vue-next'
import { rbacApi } from '../api'
import type { PermissionDTO, RoleDTO } from '../types/api'
import LoadingState from '../components/common/LoadingState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const roles = ref<RoleDTO[]>([])
const permissions = ref<PermissionDTO[]>([])
const loading = ref(false)
const errorMessage = ref<string | null>(null)

// Create/Edit Role Modal
const roleModal = ref({
  visible: false,
  isEdit: false,
  roleId: '',
  name: '',
  displayName: '',
  description: '',
  selectedPermissions: [] as string[]
})


onMounted(async () => {
  await loadData()
})

async function loadData() {
  loading.value = true
  errorMessage.value = null
  try {
    const [rolesRes, permsRes] = await Promise.all([
      rbacApi.listRoles(),
      rbacApi.listPermissions()
    ])
    roles.value = rolesRes
    permissions.value = permsRes
  } catch (err: any) {
    errorMessage.value = err.detail || err.error || '加载权限数据失败'
  } finally {
    loading.value = false
  }
}

function openCreateRoleModal() {
  roleModal.value = {
    visible: true,
    isEdit: false,
    roleId: '',
    name: '',
    displayName: '',
    description: '',
    selectedPermissions: []
  }
}

function openEditRoleModal(role: RoleDTO) {
  roleModal.value = {
    visible: true,
    isEdit: true,
    roleId: role.role_id,
    name: role.name,
    displayName: role.display_name,
    description: role.description,
    selectedPermissions: [...role.permission_ids]
  }
}

async function submitRole() {
  try {
    if (roleModal.value.isEdit) {
      await rbacApi.updateRole(roleModal.value.roleId, {
        display_name: roleModal.value.displayName,
        description: roleModal.value.description,
        permission_ids: roleModal.value.selectedPermissions
      })
    } else {
      await rbacApi.createRole({
        name: roleModal.value.name,
        display_name: roleModal.value.displayName,
        description: roleModal.value.description,
        permission_ids: roleModal.value.selectedPermissions
      })
    }
    roleModal.value.visible = false
    await loadData()
  } catch (err: any) {
    errorMessage.value = err.detail || err.error || '保存角色失败'
  }
}

async function deleteRole(roleId: string) {
  if (!confirm('确定要删除该角色吗？')) return
  try {
    await rbacApi.deleteRole(roleId)
    await loadData()
  } catch (err: any) {
    errorMessage.value = err.detail || err.error || '删除角色失败'
  }
}

function togglePermission(pid: string) {
  const idx = roleModal.value.selectedPermissions.indexOf(pid)
  if (idx > -1) {
    roleModal.value.selectedPermissions.splice(idx, 1)
  } else {
    roleModal.value.selectedPermissions.push(pid)
  }
}
</script>

<template>
  <div class="user-role-view card">
    <div class="card-header">
      <div class="header-title">
        <ShieldCheck class="header-icon text-primary" />
        <h3>RBAC 角色与权限治理矩阵</h3>
      </div>
      <button
        class="btn btn-primary btn-sm"
        @click="openCreateRoleModal"
      >
        <Plus class="btn-icon" /> 新增角色
      </button>
    </div>

    <div class="content-body">
      <LoadingState
        v-if="loading"
        text="正在加载角色和权限目录..."
      />
      <ErrorState
        v-else-if="errorMessage"
        :error="errorMessage"
        @retry="loadData"
      />

      <div
        v-else
        class="roles-grid"
      >
        <div
          v-for="role in roles"
          :key="role.role_id"
          class="role-card card"
        >
          <div class="role-card-header">
            <div>
              <h4 class="role-name">
                {{ role.display_name }}
              </h4>
              <span class="role-code">{{ role.name }}</span>
            </div>
            <span
              v-if="role.is_system"
              class="system-badge"
            >系统内置</span>
            <div
              v-else
              class="role-actions"
            >
              <button
                class="icon-btn-sm"
                title="编辑角色"
                @click="openEditRoleModal(role)"
              >
                <Edit class="action-icon" />
              </button>
              <button
                class="icon-btn-sm text-critical"
                title="删除角色"
                @click="deleteRole(role.role_id)"
              >
                <Trash2 class="action-icon" />
              </button>
            </div>
          </div>

          <p class="role-desc">
            {{ role.description || '暂无描述' }}
          </p>

          <div class="permissions-container">
            <span class="perm-title">包含权限 ({{ role.permission_ids.length }}) :</span>
            <div class="perms-pills">
              <span
                v-for="pid in role.permission_ids"
                :key="pid"
                class="perm-pill"
              >
                {{ pid }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Role Modal -->
    <div
      v-if="roleModal.visible"
      class="modal-overlay"
    >
      <div class="modal-card modal-lg">
        <div class="modal-header">
          <h3>{{ roleModal.isEdit ? '编辑角色' : '新增角色' }}</h3>
        </div>
        <div class="modal-body">
          <div class="form-row">
            <div class="form-group flex-1">
              <label class="form-label">角色代码 (英文):</label>
              <input
                v-model="roleModal.name"
                :disabled="roleModal.isEdit"
                class="form-input"
                placeholder="例如: resident_doctor"
              >
            </div>
            <div class="form-group flex-1">
              <label class="form-label">角色显示名称:</label>
              <input
                v-model="roleModal.displayName"
                class="form-input"
                placeholder="例如: 住院医师"
              >
            </div>
          </div>

          <div class="form-group mt-2">
            <label class="form-label">角色职责描述:</label>
            <input
              v-model="roleModal.description"
              class="form-input"
              placeholder="请输入角色职能说明..."
            >
          </div>

          <div class="form-group mt-2">
            <label class="form-label">配置权限清单 (点击勾选):</label>
            <div class="permissions-picker">
              <div
                v-for="p in permissions"
                :key="p.permission_id"
                class="perm-checkbox-item"
                :class="{ checked: roleModal.selectedPermissions.includes(p.permission_id) }"
                @click="togglePermission(p.permission_id)"
              >
                <span class="perm-checkbox-label">{{ p.description || p.codename }}</span>
                <span class="perm-codename">{{ p.codename }}</span>
              </div>
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <button
            class="btn btn-secondary"
            @click="roleModal.visible = false"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            @click="submitRole"
          >
            保存角色配置
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.user-role-view {
  display: flex;
  flex-direction: column;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.header-icon {
  width: 1.25rem;
  height: 1.25rem;
}

.content-body {
  padding: 1.25rem;
}

.roles-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 1.25rem;
}

.role-card {
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.role-card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.role-name {
  font-size: 1rem;
  font-weight: 700;
}

.role-code {
  font-size: 0.75rem;
  color: var(--text-muted);
  font-family: var(--font-mono);
}

.system-badge {
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  font-size: 0.6875rem;
  padding: 0.15rem 0.45rem;
  border-radius: 4px;
  color: var(--text-muted);
}

.role-actions {
  display: flex;
  gap: 0.35rem;
}

.icon-btn-sm {
  background: none;
  border: none;
  color: var(--text-secondary);
  cursor: pointer;
  padding: 0.25rem;
  border-radius: 4px;
}

.icon-btn-sm:hover {
  background-color: var(--bg-subtle);
}

.action-icon {
  width: 14px;
  height: 14px;
}

.role-desc {
  font-size: 0.8125rem;
  color: var(--text-secondary);
}

.permissions-container {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  margin-top: 0.5rem;
}

.perm-title {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text-muted);
}

.perms-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  max-height: 120px;
  overflow-y: auto;
}

.perm-pill {
  background-color: var(--primary-50);
  color: var(--primary-800);
  font-size: 0.6875rem;
  padding: 0.15rem 0.4rem;
  border-radius: 4px;
  font-family: var(--font-mono);
}

.modal-lg {
  max-width: 44rem;
}

.form-row {
  display: flex;
  gap: 1rem;
}

.flex-1 { flex: 1; }

.permissions-picker {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.5rem;
  max-height: 240px;
  overflow-y: auto;
  padding: 0.5rem;
  background-color: var(--bg-subtle);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
}

.perm-checkbox-item {
  display: flex;
  flex-direction: column;
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  background-color: var(--bg-card);
  cursor: pointer;
  transition: all var(--transition-fast);
}

.perm-checkbox-item:hover {
  border-color: var(--primary-400);
}

.perm-checkbox-item.checked {
  background-color: var(--primary-50);
  border-color: var(--primary-600);
}

.perm-checkbox-label {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--text-primary);
}

.perm-codename {
  font-size: 0.6875rem;
  color: var(--text-muted);
  font-family: var(--font-mono);
}

.btn-sm {
  padding: 0.35rem 0.75rem;
  font-size: 0.8125rem;
}

.btn-icon {
  width: 14px;
  height: 14px;
}
</style>
