<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useInventoryStore } from '@/modules/inventory/stores/inventory'
import { useManufacturingStore } from '@/modules/manufacturing/stores/manufacturing'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'

const { t } = useI18n()
const manufacturing = useManufacturingStore()
const inventory = useInventoryStore()

onMounted(() => {
  manufacturing.fetchBOMs()
  manufacturing.fetchWorkOrders()
  inventory.fetchWarehouses()
})

const showCreateModal = ref(false)
const form = reactive({
  bom: null as number | null,
  warehouse: null as number | null,
  quantity_planned: '1',
  scheduled_date: new Date().toISOString().slice(0, 10),
})
const error = ref('')
const actionError = ref('')

const completingRow = ref<any | null>(null)
const completeQty = ref('1')
const completeError = ref('')

function openCreate() {
  error.value = ''
  form.bom = null
  form.warehouse = null
  form.quantity_planned = '1'
  form.scheduled_date = new Date().toISOString().slice(0, 10)
  showCreateModal.value = true
}

async function submit() {
  error.value = ''
  if (form.bom === null || form.warehouse === null) {
    error.value = t('workOrders.errors.required')
    return
  }
  try {
    await manufacturing.createWorkOrder(form.bom, form.warehouse, form.quantity_planned, form.scheduled_date)
    showCreateModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.detail ?? t('workOrders.errors.create')
  }
}

async function release(id: number) {
  actionError.value = ''
  try {
    await manufacturing.releaseWorkOrder(id)
  } catch (e: any) {
    actionError.value = e?.response?.data?.detail ?? t('workOrders.errors.release')
  }
}

function openComplete(row: any) {
  completingRow.value = row
  const remaining = Math.max(0, Number(row.quantity_planned || 0) - Number(row.quantity_completed || 0))
  completeQty.value = String(remaining > 0 ? remaining : 1)
  completeError.value = ''
}

async function submitComplete() {
  if (!completingRow.value) return
  completeError.value = ''
  if (parseFloat(completeQty.value) <= 0) {
    completeError.value = 'Lütfen 0’dan büyük bir miktar girin.'
    return
  }
  try {
    await manufacturing.completeWorkOrder(completingRow.value.id, completeQty.value)
    completingRow.value = null
  } catch (e: any) {
    completeError.value = e?.response?.data?.detail ?? t('workOrders.errors.complete')
  }
}

const statusLabels = computed<Record<string, string>>(() => ({
  draft: t('widgets.status.draft'),
  released: t('widgets.status.released'),
  in_progress: t('widgets.status.in_progress'),
  completed: t('widgets.status.completed'),
  cancelled: t('widgets.status.cancelled'),
}))

const columns = computed<ColumnDef[]>(() => [
  { key: 'bom_item_sku', label: t('common.item') },
  { key: 'warehouse_code', label: t('common.warehouse') },
  { key: 'quantity_planned', label: t('workOrders.planned'), type: 'number' },
  { key: 'quantity_completed', label: t('workOrders.completedQty'), type: 'number' },
  { key: 'status', label: t('common.status') },
  { key: 'actions', label: '', sortable: false, filterable: false },
])
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('workOrders.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('common.addNew') }}
      </button>
    </div>

    <PageInsights screen-key="work-orders" :widgets="['production_output','work_orders_status']" :follow="manufacturing.workOrders" />
    <p v-if="actionError" class="mt-2 text-sm text-red-600">{{ actionError }}</p>

    <div class="mt-6">
      <DataTable screen-key="work-orders" :columns="columns" :rows="manufacturing.workOrders">
        <template #status="{ row }">{{ statusLabels[row.status] }}</template>
        <template #actions="{ row }">
          <button v-if="row.status === 'draft'" class="rounded bg-blue-600 px-2 py-1 text-xs font-medium text-white hover:bg-blue-700" @click="release(row.id)">
            {{ t('workOrders.release') }}
          </button>
          <button
            v-if="row.status === 'released' || row.status === 'in_progress'"
            type="button"
            class="text-xs font-medium text-blue-600 hover:underline"
            @click="openComplete(row)"
          >
            {{ t('workOrders.complete') }}
          </button>
        </template>
      </DataTable>
    </div>

    <AppModal v-if="showCreateModal" :title="t('common.addNew')" @close="showCreateModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('workOrders.selectBom') }}</label>
          <select v-model.number="form.bom" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('workOrders.selectBom') }}</option>
            <option v-for="b in manufacturing.boms" :key="b.id" :value="b.id">{{ b.item_sku }} — {{ b.name }}</option>
          </select>
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.selectWarehouse') }}</label>
          <select v-model.number="form.warehouse" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('common.selectWarehouse') }}</option>
            <option v-for="w in inventory.warehouses" :key="w.id" :value="w.id">{{ w.code }} — {{ w.name }}</option>
          </select>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('workOrders.plannedQuantity') }}</label>
            <input v-model="form.quantity_planned" type="number" step="0.01" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.date') }}</label>
            <input v-model="form.scheduled_date" type="date" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showCreateModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('common.create') }}</button>
        </div>
      </form>
    </AppModal>

    <AppModal v-if="completingRow" :title="t('workOrders.complete')" @close="completingRow = null">
      <form class="space-y-3" @submit.prevent="submitComplete">
        <p class="text-xs text-neutral-500">{{ completingRow.bom_item_sku }} — {{ completingRow.warehouse_code }}</p>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.quantity') }}</label>
          <input v-model="completeQty" type="number" step="0.01" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <p v-if="completeError" class="text-sm text-red-600">{{ completeError }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="completingRow = null">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('workOrders.complete') }}</button>
        </div>
      </form>
    </AppModal>
  </section>
</template>
