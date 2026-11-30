<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useLedgerStore } from '@/core/stores/ledger'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'
import { useEntityStore } from '@/shared/stores/entity'

const { t } = useI18n()
const ledger = useLedgerStore()
const entity = useEntityStore()
onMounted(() => ledger.fetchAccounts())
watch(() => entity.currentEntityId, () => ledger.fetchAccounts())

const editingRow = ref<any | null>(null)
const editForm = reactive({ name: '' })
const editError = ref('')

function openEdit(row: any) {
  editingRow.value = row
  editForm.name = row.name ?? ''
  editError.value = ''
}

async function submitEdit() {
  if (!editingRow.value) return
  editError.value = ''
  try {
    await ledger.updateAccount(editingRow.value.id, { name: editForm.name })
    editingRow.value = null
  } catch (e: any) {
    editError.value = e?.response?.data?.detail ?? 'Kayıt başarısız.'
  }
}

const columns = computed<ColumnDef[]>(() => [
  { key: 'code', label: t('common.code') },
  { key: 'name', label: t('common.accountName'), editable: true },
  { key: 'account_type', label: t('common.type') },
])

async function onCellEdit({ row, column, value }: { row: any; column: string; value: any }) {
  await ledger.updateAccount(row.id, { [column]: value })
}
</script>

<template>
  <section class="p-8">
    <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('accounts.title') }}</h1>
    <PageInsights screen-key="accounts" :widgets="['balances_by_type','expense_breakdown']" :follow="ledger.accounts" />

    <div class="mt-4">
      <DataTable screen-key="accounts" :columns="columns" :rows="ledger.accounts" show-edit @cell-edit="onCellEdit" @edit-row="openEdit" />
    </div>

    <AppModal v-if="editingRow" :title="t('common.edit')" @close="editingRow = null">
      <form class="space-y-3" @submit.prevent="submitEdit">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.accountName') }}</label>
          <input v-model="editForm.name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <p v-if="editError" class="text-sm text-red-600">{{ editError }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="editingRow = null">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('common.save') }}</button>
        </div>
      </form>
    </AppModal>
  </section>
</template>
