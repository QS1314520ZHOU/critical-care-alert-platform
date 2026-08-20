<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ShoppingCart, RefreshCw, XCircle, Plus, CheckCircle2, AlertTriangle, ClipboardList } from 'lucide-vue-next'
import { emergencyCartApi } from '../api'
import LoadingState from '../components/common/LoadingState.vue'
import EmptyState from '../components/common/EmptyState.vue'
import ErrorState from '../components/common/ErrorState.vue'

const carts = ref<any[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const selected = ref<any | null>(null)
const items = ref<any[]>([])
const checks = ref<any[]>([])
const showCreateModal = ref(false)
const showItemModal = ref(false)
const createForm = ref({ cart_code: '', cart_name: '', location: '', dept_code: '', dept_name: '' })
const itemForm = ref({ item_type: 'drug', name: '', specification: '', quantity: 0, required_quantity: 0, unit: '', batch_number: '' })

const statusColors: Record<string, string> = { ready: '#22c55e', in_use: '#ef4444', restocking: '#f59e0b', maintenance: '#8b5cf6', expired: '#6b7280' }

async function loadData() {
  loading.value = true; error.value = null
  try { carts.value = (await emergencyCartApi.list()).carts } catch (e: any) { error.value = e.message } finally { loading.value = false }
}
async function viewDetail(id: string) { selected.value = await emergencyCartApi.get(id); items.value = (await emergencyCartApi.listItems(id)).items; checks.value = (await emergencyCartApi.getChecks(id)).records }
async function addItem() {
  if (!selected.value) return
  await emergencyCartApi.addItem(selected.value.cart_id, itemForm.value)
  items.value = (await emergencyCartApi.listItems(selected.value.cart_id)).items
  showItemModal.value = false
  itemForm.value = { item_type: 'drug', name: '', specification: '', quantity: 0, required_quantity: 0, unit: '', batch_number: '' }
}
async function checkCart() {
  if (!selected.value) return
  const record = await emergencyCartApi.check(selected.value.cart_id, { checker_name: '当前用户', check_type: 'daily' })
  checks.value = (await emergencyCartApi.getChecks(selected.value.cart_id)).records
  if (!record.is_complete) { alert(`检查发现缺失: ${record.missing_items.join(', ')}\n过期: ${record.expired_items.join(', ')}`) }
}
async function transitionCart(target: string) {
  if (!selected.value) return
  selected.value = await emergencyCartApi.transition(selected.value.cart_id, { target_status: target, expected_version: selected.value.version })
  await loadData()
}
async function createCart() { await emergencyCartApi.create(createForm.value); showCreateModal.value = false; await loadData() }
onMounted(loadData)
</script>

<template>
  <div class="p-6 space-y-6">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-bold flex items-center gap-2"><ShoppingCart class="w-6 h-6" /> 抢救车管理</h1>
      <div class="flex gap-2">
        <button @click="loadData" class="btn-secondary"><RefreshCw class="w-4 h-4" /></button>
        <button @click="showCreateModal = true" class="btn-primary"><Plus class="w-4 h-4" /> 添加抢救车</button>
      </div>
    </div>

    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :message="error" @retry="loadData" />
    <EmptyState v-else-if="carts.length === 0" message="暂无抢救车" />

    <div v-else class="grid grid-cols-2 md:grid-cols-3 gap-3">
      <div v-for="c in carts" :key="c.cart_id" class="card cursor-pointer hover:shadow-md transition" @click="viewDetail(c.cart_id)">
        <div class="flex items-center justify-between mb-2">
          <div class="font-semibold">{{ c.cart_code }}</div>
          <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[c.status] }">{{ c.status_label }}</span>
        </div>
        <div class="text-sm text-gray-500">{{ c.location || c.cart_name }}</div>
        <div class="text-xs text-gray-400 mt-1">最后检查: {{ c.last_checked_at ? new Date(c.last_checked_at).toLocaleDateString() : '未检查' }}</div>
      </div>
    </div>

    <div v-if="selected" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="selected = null">
      <div class="bg-white rounded-xl p-6 w-[800px] max-h-[85vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h2 class="text-xl font-bold">{{ selected.cart_code }} 详情</h2>
          <button @click="selected = null"><XCircle class="w-5 h-5" /></button>
        </div>
        <div class="grid grid-cols-3 gap-3 text-sm mb-4">
          <div><span class="text-gray-500">位置:</span> {{ selected.location }}</div>
          <div><span class="text-gray-500">科室:</span> {{ selected.dept_name }}</div>
          <div><span class="text-gray-500">状态:</span> <span class="px-2 py-0.5 rounded text-xs text-white" :style="{ backgroundColor: statusColors[selected.status] }">{{ selected.status_label }}</span></div>
        </div>

        <div class="flex gap-2 mb-4">
          <button @click="showItemModal = true" class="btn-primary"><Plus class="w-4 h-4" /> 添加物品</button>
          <button @click="checkCart" class="btn-secondary"><ClipboardList class="w-4 h-4" /> 检查</button>
          <button v-if="selected.status === 'ready'" @click="transitionCart('in_use')" class="btn-danger">使用中</button>
          <button v-if="selected.status === 'in_use'" @click="transitionCart('restocking')" class="btn-secondary">补给中</button>
          <button v-if="selected.status === 'restocking'" @click="transitionCart('ready')" class="btn-success">就绪</button>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <div>
            <h3 class="font-semibold mb-2">物品清单 ({{ items.length }})</h3>
            <div class="space-y-1 max-h-60 overflow-y-auto">
              <div v-for="i in items" :key="i.item_id" class="flex items-center justify-between text-sm p-2 bg-gray-50 rounded">
                <div><span class="font-medium">{{ i.name }}</span> <span class="text-gray-500">{{ i.specification }}</span></div>
                <div class="flex items-center gap-2">
                  <span class="text-sm">{{ i.quantity }}/{{ i.required_quantity }} {{ i.unit }}</span>
                  <span v-if="i.quantity < i.required_quantity" class="text-red-500"><AlertTriangle class="w-4 h-4" /></span>
                  <span v-else class="text-green-500"><CheckCircle2 class="w-4 h-4" /></span>
                </div>
              </div>
              <div v-if="items.length === 0" class="text-sm text-gray-400">暂无物品</div>
            </div>
          </div>
          <div>
            <h3 class="font-semibold mb-2">检查记录 ({{ checks.length }})</h3>
            <div class="space-y-1 max-h-60 overflow-y-auto">
              <div v-for="c in checks" :key="c.check_id" class="text-sm p-2 bg-gray-50 rounded">
                <div class="flex items-center justify-between">
                  <span>{{ c.checker_name }} - {{ c.check_type }}</span>
                  <span v-if="c.is_complete" class="text-green-500 text-xs">齐全</span>
                  <span v-else class="text-red-500 text-xs">缺失</span>
                </div>
                <div class="text-xs text-gray-400">{{ new Date(c.checked_at).toLocaleString() }}</div>
              </div>
              <div v-if="checks.length === 0" class="text-sm text-gray-400">暂无检查记录</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="showItemModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showItemModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">添加物品</h2>
        <div class="space-y-3">
          <select v-model="itemForm.item_type" class="input-field"><option value="drug">药品</option><option value="equipment">设备</option><option value="consumable">耗材</option></select>
          <input v-model="itemForm.name" placeholder="名称" class="input-field" />
          <input v-model="itemForm.specification" placeholder="规格" class="input-field" />
          <div class="grid grid-cols-3 gap-2">
            <div><label class="text-xs text-gray-500">数量</label><input v-model.number="itemForm.quantity" type="number" class="input-field" /></div>
            <div><label class="text-xs text-gray-500">要求数量</label><input v-model.number="itemForm.required_quantity" type="number" class="input-field" /></div>
            <div><label class="text-xs text-gray-500">单位</label><input v-model="itemForm.unit" class="input-field" /></div>
          </div>
          <input v-model="itemForm.batch_number" placeholder="批次号" class="input-field" />
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showItemModal = false" class="btn-secondary">取消</button>
          <button @click="addItem" class="btn-primary">添加</button>
        </div>
      </div>
    </div>

    <div v-if="showCreateModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="showCreateModal = false">
      <div class="bg-white rounded-xl p-6 w-[500px]">
        <h2 class="text-xl font-bold mb-4">添加抢救车</h2>
        <div class="space-y-3">
          <input v-model="createForm.cart_code" placeholder="编号 (如 CART-01)" class="input-field" />
          <input v-model="createForm.cart_name" placeholder="名称" class="input-field" />
          <input v-model="createForm.location" placeholder="存放位置" class="input-field" />
          <input v-model="createForm.dept_code" placeholder="科室代码" class="input-field" />
          <input v-model="createForm.dept_name" placeholder="科室名称" class="input-field" />
        </div>
        <div class="flex gap-2 mt-4 justify-end">
          <button @click="showCreateModal = false" class="btn-secondary">取消</button>
          <button @click="createCart" class="btn-primary">创建</button>
        </div>
      </div>
    </div>
  </div>
</template>
