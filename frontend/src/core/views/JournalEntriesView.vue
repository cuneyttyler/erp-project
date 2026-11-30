<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useLedgerStore, type JournalLineInput } from '@/core/stores/ledger'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'
import { useEntityStore } from '@/shared/stores/entity'

const { t } = useI18n()
const ledger = useLedgerStore()
const entity = useEntityStore()

function refresh() {
  ledger.fetchAccounts()
  ledger.fetchEntries()
}

onMounted(refresh)
watch(() => entity.currentEntityId, refresh)

const showCreateModal = ref(false)
const form = reactive({
  date: new Date().toISOString().slice(0, 10),
  memo: '',
  lines: [
    { account: null as number | null, debit: '0', credit: '0', description: '' },
    { account: null as number | null, debit: '0', credit: '0', description: '' },
  ],
})
const error = ref('')
const actionError = ref('')
const submitting = ref(false)
const viewingEntry = ref<any | null>(null)

const totalDebit = computed(() =>
  form.lines.reduce((sum, l) => sum + (parseFloat(l.debit) || 0), 0),
)
const totalCredit = computed(() =>
  form.lines.reduce((sum, l) => sum + (parseFloat(l.credit) || 0), 0),
)
const isBalanced = computed(
  () => totalDebit.value === totalCredit.value && totalDebit.value > 0,
)

function openCreate() {
  error.value = ''
  form.date = new Date().toISOString().slice(0, 10)
  form.memo = ''
  form.lines = [
    { account: null, debit: '0', credit: '0', description: '' },
    { account: null, debit: '0', credit: '0', description: '' },
  ]
  showCreateModal.value = true
}

function addLine() {
  form.lines.push({ account: null, debit: '0', credit: '0', description: '' })
}

async function submit() {
  error.value = ''
  if (!isBalanced.value) {
    error.value = t('journal.errors.unbalanced')
    return
  }
  submitting.value = true
  try {
    const lines: JournalLineInput[] = form.lines
      .filter((l) => l.account !== null)
      .map((l) => ({ account: l.account as number, debit: l.debit, credit: l.credit, description: l.description }))
    await ledger.createEntry(form.date, form.memo, lines)
    showCreateModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.lines?.[0] ?? e?.response?.data?.detail ?? t('journal.errors.create')
  } finally {
    submitting.value = false
  }
}

async function post(id: number) {
  actionError.value = ''
  try {
    await ledger.postEntry(id)
  } catch (e: any) {
    actionError.value = e?.response?.data?.detail ?? 'Kayıt onaylanamadı.'
  }
}

const columns = computed<ColumnDef[]>(() => [
  { key: 'date', label: t('common.date') },
  { key: 'memo', label: t('common.description') },
  { key: 'status', label: t('common.status') },
  { key: 'actions', label: '', sortable: false, filterable: false },
])
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('journal.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('common.addNew') }}
      </button>
    </div>

    <PageInsights screen-key="journal-entries" :widgets="['journal_activity','revenue_expense_trend']" :follow="ledger.entries" />
    <p v-if="actionError" class="mt-2 text-sm text-red-600">{{ actionError }}</p>

    <div class="mt-6">
      <DataTable screen-key="journal-entries" :columns="columns" :rows="ledger.entries" show-edit @edit-row="viewingEntry = $event">
        <template #status="{ row }">
          <span :class="row.status === 'posted' ? 'text-emerald-600' : 'text-amber-600'">
            {{ row.status === 'posted' ? t('widgets.status.posted') : t('widgets.status.draft') }}
          </span>
        </template>
        <template #actions="{ row }">
          <button v-if="row.status === 'draft'" class="text-sm text-blue-600 hover:underline" @click="post(row.id)">
            {{ t('journal.post') }}
          </button>
        </template>
      </DataTable>
    </div>

    <AppModal v-if="showCreateModal" :title="t('common.createDraft')" @close="showCreateModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div class="flex gap-2">
          <input v-model="form.date" type="date" class="rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          <input v-model="form.memo" :placeholder="t('common.description')" class="flex-1 rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div v-for="(line, i) in form.lines" :key="i" class="flex items-center gap-2">
          <select v-model.number="line.account" class="min-w-0 flex-1 rounded border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('common.selectAccount') }}</option>
            <option v-for="a in ledger.accounts" :key="a.id" :value="a.id">{{ a.code }} — {{ a.name }}</option>
          </select>
          <input v-model="line.debit" type="number" step="0.01" :placeholder="t('common.debit')" class="w-24 rounded border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          <input v-model="line.credit" type="number" step="0.01" :placeholder="t('common.credit')" class="w-24 rounded border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <button type="button" class="block text-sm text-blue-600 hover:underline" @click="addLine">{{ t('journal.addRow') }}</button>
        <p class="text-xs text-neutral-500">
          {{ t('journal.totalDebit') }}: {{ totalDebit.toFixed(2) }} · {{ t('journal.totalCredit') }}: {{ totalCredit.toFixed(2) }}
          <span v-if="isBalanced" class="text-emerald-600">{{ t('journal.balanced') }}</span>
        </p>
        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showCreateModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" :disabled="submitting" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50">{{ t('common.createDraft') }}</button>
        </div>
      </form>
    </AppModal>

    <AppModal v-if="viewingEntry" :title="`${t('journal.title')} #${viewingEntry.id}`" @close="viewingEntry = null">
      <div class="space-y-2 text-sm">
        <p><strong>{{ t('common.date') }}:</strong> {{ viewingEntry.date }}</p>
        <p><strong>{{ t('common.description') }}:</strong> {{ viewingEntry.memo }}</p>
        <p><strong>{{ t('common.status') }}:</strong> {{ viewingEntry.status }}</p>
        <div v-if="viewingEntry.lines?.length" class="mt-2 rounded border border-neutral-200 p-2 text-xs dark:border-neutral-700">
          <div v-for="(l, idx) in viewingEntry.lines" :key="idx" class="flex justify-between py-0.5">
            <span>{{ l.account_code ?? l.account }}</span>
            <span>B: {{ l.debit }} / A: {{ l.credit }}</span>
          </div>
        </div>
      </div>
    </AppModal>
  </section>
</template>
