<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useARAPStore } from '@/core/stores/arap'
import { useSalesCrmStore } from '@/modules/sales_crm/stores/salesCrm'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'

const { t } = useI18n()
const salesCrm = useSalesCrmStore()
const arap = useARAPStore()

onMounted(() => {
  salesCrm.fetchLeads()
  arap.fetchParties()
})

const showModal = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({ name: '', source: '' })
const error = ref('')
const actionError = ref('')
const winTargets = reactive<Record<number, number | null>>({})

function openCreate() {
  editingId.value = null
  form.name = ''
  form.source = ''
  error.value = ''
  showModal.value = true
}

function openEdit(row: any) {
  editingId.value = row.id
  form.name = row.name ?? ''
  form.source = row.source ?? ''
  error.value = ''
  showModal.value = true
}

async function submit() {
  error.value = ''
  if (!form.name.trim()) return
  try {
    if (editingId.value) {
      await salesCrm.updateLead(editingId.value, { ...form })
    } else {
      await salesCrm.createLead({ ...form })
    }
    showModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.detail ?? 'Kayıt başarısız.'
  }
}

async function win(rowId: number) {
  actionError.value = ''
  const target = winTargets[rowId]
  if (!target) {
    actionError.value = t('leads.selectParty')
    return
  }
  try {
    await salesCrm.winLead(rowId, target)
  } catch (e: any) {
    actionError.value = e?.response?.data?.detail ?? 'İşlem başarısız.'
  }
}

const statusLabels = computed<Record<string, string>>(() => ({
  new: t('widgets.status.new'),
  qualified: t('widgets.status.qualified'),
  won: t('widgets.status.won'),
  lost: t('widgets.status.lost'),
}))

const columns = computed<ColumnDef[]>(() => [
  { key: 'name', label: t('leads.name'), editable: true },
  { key: 'source', label: t('leads.source'), editable: true },
  { key: 'status', label: t('common.status') },
  { key: 'actions', label: '', sortable: false, filterable: false },
])

async function onCellEdit({ row, column, value }: { row: any; column: string; value: any }) {
  await salesCrm.updateLead(row.id, { [column]: value })
}
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('leads.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('common.addNew') }}
      </button>
    </div>

    <PageInsights screen-key="leads" :widgets="['sales_pipeline','leads_by_source']" :follow="salesCrm.leads" />
    <p v-if="actionError" class="mt-2 text-sm text-red-600">{{ actionError }}</p>

    <div class="mt-6">
      <DataTable screen-key="leads" :columns="columns" :rows="salesCrm.leads" show-edit @cell-edit="onCellEdit" @edit-row="openEdit">
        <template #status="{ row }">{{ statusLabels[row.status] }}</template>
        <template #actions="{ row }">
          <div v-if="row.status === 'new'" class="flex items-center gap-2">
            <button class="text-xs text-blue-600 hover:underline" @click="salesCrm.qualifyLead(row.id)">{{ t('leads.qualify') }}</button>
            <button class="text-xs text-red-600 hover:underline" @click="salesCrm.loseLead(row.id)">{{ t('widgets.status.lost') }}</button>
          </div>
          <div v-else-if="row.status === 'qualified'" class="flex items-center gap-2">
            <select v-model.number="winTargets[row.id]" class="rounded border border-neutral-300 px-1 py-0.5 text-xs dark:border-neutral-700 dark:bg-neutral-800">
              <option :value="null" disabled>{{ t('leads.selectParty') }}</option>
              <option v-for="p in arap.parties" :key="p.id" :value="p.id">{{ p.name }}</option>
            </select>
            <button class="text-xs text-emerald-600 hover:underline" @click="win(row.id)">
              {{ t('widgets.status.won') }}
            </button>
            <button class="text-xs text-red-600 hover:underline" @click="salesCrm.loseLead(row.id)">{{ t('widgets.status.lost') }}</button>
          </div>
        </template>
      </DataTable>
    </div>

    <AppModal v-if="showModal" :title="editingId ? t('common.edit') : t('common.addNew')" @close="showModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('leads.name') }}</label>
          <input v-model="form.name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('leads.source') }}</label>
          <input v-model="form.source" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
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
