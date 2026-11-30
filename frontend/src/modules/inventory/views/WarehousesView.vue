<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useInventoryStore } from '@/modules/inventory/stores/inventory'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'

const { t } = useI18n()
const inventory = useInventoryStore()
onMounted(() => inventory.fetchWarehouses())

const showModal = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({ code: '', name: '' })
const error = ref('')

function openCreate() {
  editingId.value = null
  form.code = ''
  form.name = ''
  error.value = ''
  showModal.value = true
}

function openEdit(row: any) {
  editingId.value = row.id
  form.code = row.code ?? ''
  form.name = row.name ?? ''
  error.value = ''
  showModal.value = true
}

async function submit() {
  error.value = ''
  if (!form.code.trim() || !form.name.trim()) return
  try {
    if (editingId.value) {
      await inventory.updateWarehouse(editingId.value, { code: form.code, name: form.name })
    } else {
      await inventory.createWarehouse(form.code, form.name)
    }
    showModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.detail ?? 'Kayıt başarısız.'
  }
}

const columns = computed<ColumnDef[]>(() => [
  { key: 'code', label: t('common.code') },
  { key: 'name', label: t('common.name'), editable: true },
])

async function onCellEdit({ row, column, value }: { row: any; column: string; value: any }) {
  await inventory.updateWarehouse(row.id, { [column]: value })
}
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('warehouses.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('common.addNew') }}
      </button>
    </div>

    <PageInsights screen-key="warehouses" :widgets="['stock_by_warehouse','stock_flow']" :follow="inventory.warehouses" />

    <div class="mt-6">
      <DataTable screen-key="warehouses" :columns="columns" :rows="inventory.warehouses" show-edit @cell-edit="onCellEdit" @edit-row="openEdit" />
    </div>

    <AppModal v-if="showModal" :title="editingId ? t('common.edit') : t('common.addNew')" @close="showModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.code') }}</label>
          <input v-model="form.code" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.name') }}</label>
          <input v-model="form.name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('common.save') }}</button>
        </div>
      </form>
    </AppModal>
  </section>
</template>
