import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { rbacApi } from '../api'
import type { PermissionDTO, RoleDTO } from '../types/api'

export const useAuthStore = defineStore('auth', () => {
  const actorId = ref(localStorage.getItem('ccalert_actor_id') || 'demo-clinician-001')
  const organizationId = ref(localStorage.getItem('ccalert_org_id') || 'org-demo')
  const facilityId = ref(localStorage.getItem('ccalert_facility_id') || 'fac-demo')
  const activeRoles = ref<string[]>(
    (localStorage.getItem('ccalert_roles') || 'clinician,nurse').split(',').map((r) => r.trim()).filter(Boolean)
  )

  const roles = ref<RoleDTO[]>([])
  const permissions = ref<PermissionDTO[]>([])
  const isDark = ref(localStorage.getItem('ccalert_theme') === 'dark')

  const isAuthenticated = computed(() => !!actorId.value)
  const isClinician = computed(() => activeRoles.value.includes('clinician'))
  const isNurse = computed(() => activeRoles.value.includes('nurse'))
  const isAdmin = computed(() => activeRoles.value.includes('admin'))

  function setActor(id: string, org: string, facility: string, newRoles: string[]) {
    actorId.value = id
    organizationId.value = org
    facilityId.value = facility
    activeRoles.value = newRoles

    localStorage.setItem('ccalert_actor_id', id)
    localStorage.setItem('ccalert_org_id', org)
    localStorage.setItem('ccalert_facility_id', facility)
    localStorage.setItem('ccalert_roles', newRoles.join(','))
  }

  function toggleTheme() {
    isDark.value = !isDark.value
    localStorage.setItem('ccalert_theme', isDark.value ? 'dark' : 'light')
    if (isDark.value) {
      document.documentElement.classList.add('dark-theme')
    } else {
      document.documentElement.classList.remove('dark-theme')
    }
  }

  async function loadPermissions() {
    try {
      permissions.value = await rbacApi.getUserPermissions(actorId.value)
    } catch {
      permissions.value = []
    }
  }

  function hasPermission(codename: string): boolean {
    if (isAdmin.value) return true
    return permissions.value.some((p) => p.codename === codename)
  }

  return {
    actorId,
    organizationId,
    facilityId,
    activeRoles,
    roles,
    permissions,
    isDark,
    isAuthenticated,
    isClinician,
    isNurse,
    isAdmin,
    setActor,
    toggleTheme,
    loadPermissions,
    hasPermission
  }
})
