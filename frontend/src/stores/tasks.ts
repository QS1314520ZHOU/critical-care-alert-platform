import { defineStore } from 'pinia'
import { ref } from 'vue'
import { tasksApi } from '../api'
import type { ClinicalTaskDTO, TaskStatusCountsDTO } from '../types/api'

export const useTaskStore = defineStore('tasks', () => {
  const myTasks = ref<ClinicalTaskDTO[]>([])
  const availableTasks = ref<ClinicalTaskDTO[]>([])
  const allTasks = ref<ClinicalTaskDTO[]>([])
  const statusCounts = ref<TaskStatusCountsDTO>({
    total: 0,
    pending: 0,
    assigned: 0,
    in_progress: 0,
    completed: 0,
    overdue: 0,
    escalated: 0
  })

  const activeTab = ref<'my' | 'available' | 'all'>('my')
  const loading = ref(false)
  const errorMessage = ref<string | null>(null)

  async function loadTasks() {
    loading.value = true
    errorMessage.value = null
    try {
      const [myRes, availRes, allRes, countsRes] = await Promise.all([
        tasksApi.myTasks(),
        tasksApi.availableTasks(),
        tasksApi.list(),
        tasksApi.getStatusCounts()
      ])
      myTasks.value = myRes
      availableTasks.value = availRes
      allTasks.value = allRes
      statusCounts.value = countsRes
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '获取任务数据失败'
    } finally {
      loading.value = false
    }
  }

  async function assignTask(taskId: string, assigneeId: string) {
    try {
      await tasksApi.assign(taskId, assigneeId)
      await loadTasks()
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '分配任务失败'
      return false
    }
  }

  async function startTask(taskId: string) {
    try {
      await tasksApi.start(taskId)
      await loadTasks()
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '启动任务失败'
      return false
    }
  }

  async function completeTask(taskId: string, notes?: string) {
    try {
      await tasksApi.complete(taskId, notes)
      await loadTasks()
      return true
    } catch (err: any) {
      errorMessage.value = err.detail || err.error || '完成任务失败'
      return false
    }
  }

  return {
    myTasks,
    availableTasks,
    allTasks,
    statusCounts,
    activeTab,
    loading,
    errorMessage,
    loadTasks,
    assignTask,
    startTask,
    completeTask
  }
})
