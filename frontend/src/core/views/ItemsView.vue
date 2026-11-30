<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useCatalogStore } from '@/core/stores/catalog'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'

const { t } = useI18n()
const catalog = useCatalogStore()
onMounted(() => catalog.fetchItems())

const showModal = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({
  sku: '',
  name: '',
  unit_of_measure: 'adet',
  cost_method: 'weighted_average' as 'fifo' | 'weighted_average',
  is_active: true,
})
const error = ref('')

function openCreate() {
  editingId.value = null
  form.sku = ''
  form.name = ''
  form.unit_of_measure = 'adet'
  form.cost_method = 'weighted_average'
  form.is_active = true
  error.value = ''
  showModal.value = true
}

function openEdit(row: any) {
  editingId.value = row.id
  form.sku = row.sku ?? ''
  form.name = row.name ?? ''
  form.unit_of_measure = row.unit_of_measure ?? 'adet'
  form.cost_method = row.cost_method ?? 'weighted_average'
  form.is_active = row.is_active ?? true
  error.value = ''
  showModal.value = true
}

async function submit() {
  error.value = ''
  if (!form.sku.trim() || !form.name.trim()) return
  try {
    if (editingId.value) {
      await catalog.updateItem(editingId.value, { ...form })
    } else {
      await catalog.createItem({ ...form })
    }
    showModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.detail ?? 'Kayıt başarısız.'
  }
}

const columns = computed<ColumnDef[]>(() => [
  { key: 'sku', label: t('common.sku'), editable: true },
  { key: 'name', label: t('common.name'), editable: true },
  { key: 'unit_of_measure', label: t('common.unit'), editable: true },
  {
    key: 'cost_method',
    label: t('items.costMethod'),
    editable: true,
    type: 'select',
    options: [
      { value: 'fifo', label: t('items.fifo') },
      { value: 'weighted_average', label: t('items.weightedAverage') },
    ],
  },
  { key: 'is_active', label: t('common.active'), editable: true, type: 'boolean' },
])

async function onCellEdit({ row, column, value }: { row: any; column: string; value: any }) {
  await catalog.updateItem(row.id, { [column]: value })
}
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('items.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('common.addNew') }}
      </button>
    </div>

    <PageInsights screen-key="items" :widgets="['top_moving_items','top_stock_items']" :follow="catalog.items" />

    <div class="mt-6">
      <DataTable screen-key="items" :columns="columns" :rows="catalog.items" show-edit @cell-edit="onCellEdit" @edit-row="openEdit" />
    </div>

    <AppModal v-if="showModal" :title="editingId ? t('common.edit') : t('common.addNew')" @close="showModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.sku') }}</label>
            <input v-model="form.sku" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.unit') }}</label>
            <input v-model="form.unit_of_measure" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.name') }}</label>
          <input v-model="form.name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('items.costMethod') }}</label>
          <select v-model="form.cost_method" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option value="weighted_average">{{ t('items.weightedAverage') }}</option>
            <option value="fifo">{{ t('items.fifo') }}</option>
          </select>
        </div>
        <label class="flex items-center gap-2 text-sm">
          <input v-model="form.is_active" type="checkbox" />
          {{ t('common.active') }}
        </label>
        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('common.save') }}</button>
        </div>
      </form>
    </AppModal>
  </section>
</template>
