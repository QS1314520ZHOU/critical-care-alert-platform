import { describe, it, expect, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useAuthStore } from '../stores/auth'

describe('Auth Store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
  })

  it('initializes with default demo actor', () => {
    const store = useAuthStore()
    expect(store.actorId).toBe('demo-clinician-001')
    expect(store.organizationId).toBe('org-demo')
    expect(store.isClinician).toBe(true)
  })

  it('updates actor details properly', () => {
    const store = useAuthStore()
    store.setActor('nurse-88', 'org-hospital-1', 'fac-icu', ['nurse'])
    expect(store.actorId).toBe('nurse-88')
    expect(store.organizationId).toBe('org-hospital-1')
    expect(store.isNurse).toBe(true)
    expect(store.isClinician).toBe(false)
  })

  it('toggles theme between light and dark', () => {
    const store = useAuthStore()
    const initial = store.isDark
    store.toggleTheme()
    expect(store.isDark).toBe(!initial)
  })
})
