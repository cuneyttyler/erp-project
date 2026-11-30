<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useARAPStore } from '@/core/stores/arap'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'
import { useEntityStore } from '@/shared/stores/entity'

const { t } = useI18n()
const arap = useARAPStore()
const entity = useEntityStore()
onMounted(() => arap.fetchParties())
watch(() => entity.currentEntityId, () => arap.fetchParties())

const showModal = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({
  name: '',
  party_type: 'customer' as 'customer' | 'vendor' | 'both',
  tax_id: '',
  email: '',
  phone: '',
})
const error = ref('')

function openCreate() {
  editingId.value = null
  form.name = ''
  form.party_type = 'customer'
  form.tax_id = ''
  form.email = ''
  form.phone = ''
  error.value = ''
  showModal.value = true
}

function openEdit(row: any) {
  editingId.value = row.id
  form.name = row.name ?? ''
  form.party_type = row.party_type ?? 'customer'
  form.tax_id = row.tax_id ?? ''
  form.email = row.email ?? ''
  form.phone = row.phone ?? ''
  error.value = ''
  showModal.value = true
}

async function submit() {
  error.value = ''
  if (!form.name.trim()) return
  try {
    if (editingId.value) {
      await arap.updateParty(editingId.value, { ...form })
    } else {
      await arap.createParty({ ...form })
    }
    showModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.detail ?? 'Kayıt başarısız.'
  }
}

const columns = computed<ColumnDef[]>(() => [
  { key: 'name', label: t('common.name'), editable: true },
  {
    key: 'party_type',
    label: t('common.type'),
    editable: true,
    type: 'select',
    options: [
      { value: 'customer', label: t('common.customer') },
      { value: 'vendor', label: t('common.vendor') },
      { value: 'both', label: t('parties.both') },
    ],
  },
  { key: 'tax_id', label: t('parties.taxId'), editable: true },
  { key: 'email', label: t('common.email'), editable: true },
  { key: 'phone', label: 'Telefon', editable: true },
])

async function onCellEdit({ row, column, value }: { row: any; column: string; value: any }) {
  await arap.updateParty(row.id, { [column]: value })
}
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('parties.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('common.addNew') }}
      </button>
    </div>

    <PageInsights screen-key="parties" :widgets="['top_customers','top_vendors']" :follow="arap.parties" />

    <div class="mt-6">
      <DataTable screen-key="parties" :columns="columns" :rows="arap.parties" show-edit @cell-edit="onCellEdit" @edit-row="openEdit" />
    </div>

    <AppModal v-if="showModal" :title="editingId ? t('common.edit') : t('common.addNew')" @close="showModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.name') }}</label>
          <input v-model="form.name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.type') }}</label>
            <select v-model="form.party_type" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
              <option value="customer">{{ t('common.customer') }}</option>
              <option value="vendor">{{ t('common.vendor') }}</option>
              <option value="both">{{ t('parties.both') }}</option>
            </select>
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('parties.taxId') }}</label>
            <input v-model="form.tax_id" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.email') }}</label>
            <input v-model="form.email" type="email" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">Telefon</label>
            <input v-model="form.phone" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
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
