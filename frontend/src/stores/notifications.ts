import { defineStore } from 'pinia'
import { ref } from 'vue'
import { notificationsApi } from '../api'
import type { NotificationDTO } from '../types/api'

export const useNotificationStore = defineStore('notifications', () => {
  const notifications = ref<NotificationDTO[]>([])
  const unreadCount = ref(0)
  const loading = ref(false)
  const activeFilter = ref<'all' | 'unread' | 'critical'>('all')

  async function loadNotifications() {
    loading.value = true
    try {
      const [listRes, countRes] = await Promise.all([
        notificationsApi.list(),
        notificationsApi.unreadCount()
      ])
      notifications.value = listRes
      unreadCount.value = countRes.unread_count
    } catch {
      // Best effort
    } finally {
      loading.value = false
    }
  }

  async function markAsRead(notificationId: string) {
    try {
      await notificationsApi.markRead(notificationId)
      const n = notifications.value.find((item) => item.notification_id === notificationId)
      if (n && !n.is_read) {
        n.is_read = true
        unreadCount.value = Math.max(0, unreadCount.value - 1)
      }
    } catch {
      // Best effort
    }
  }

  async function acknowledge(notificationId: string) {
    try {
      await notificationsApi.acknowledge(notificationId)
      const n = notifications.value.find((item) => item.notification_id === notificationId)
      if (n) {
        n.is_acknowledged = true
        n.is_read = true
      }
    } catch {
      // Best effort
    }
  }

  return {
    notifications,
    unreadCount,
    loading,
    activeFilter,
    loadNotifications,
    markAsRead,
    acknowledge
  }
})
