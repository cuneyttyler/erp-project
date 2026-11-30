<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useARAPStore, type DocumentLineInput } from '@/core/stores/arap'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'
import { useEntityStore } from '@/shared/stores/entity'

const { t } = useI18n()
const arap = useARAPStore()
const entity = useEntityStore()

function refresh() {
  arap.fetchParties()
  arap.fetchBills()
}

onMounted(refresh)
watch(() => entity.currentEntityId, refresh)

const showCreateModal = ref(false)
const form = reactive({
  party: null as number | null,
  issue_date: new Date().toISOString().slice(0, 10),
  due_date: new Date().toISOString().slice(0, 10),
  memo: '',
  lines: [{ description: '', quantity: '1', unit_price: '0' } as DocumentLineInput],
})
const error = ref('')
const actionError = ref('')

const editingRow = ref<any | null>(null)
const editForm = reactive({ due_date: '', memo: '' })
const editError = ref('')

const payingRow = ref<any | null>(null)
const payForm = reactive({ amount: '', date: new Date().toISOString().slice(0, 10) })
const payError = ref('')

function openCreate() {
  error.value = ''
  form.party = null
  form.issue_date = new Date().toISOString().slice(0, 10)
  form.due_date = new Date().toISOString().slice(0, 10)
  form.memo = ''
  form.lines = [{ description: '', quantity: '1', unit_price: '0' }]
  showCreateModal.value = true
}

function addLine() {
  form.lines.push({ description: '', quantity: '1', unit_price: '0' })
}

async function submit() {
  error.value = ''
  if (form.party === null) {
    error.value = t('bills.errors.vendor')
    return
  }
  try {
    await arap.createBill(form.party, form.issue_date, form.due_date, form.memo, form.lines)
    showCreateModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.lines?.[0] ?? e?.response?.data?.detail ?? t('bills.errors.create')
  }
}

function openEdit(row: any) {
  editingRow.value = row
  editForm.due_date = row.due_date ?? ''
  editForm.memo = row.memo ?? ''
  editError.value = ''
}

async function submitEdit() {
  if (!editingRow.value) return
  editError.value = ''
  try {
    await arap.updateBill(editingRow.value.id, { due_date: editForm.due_date, memo: editForm.memo })
    editingRow.value = null
  } catch (e: any) {
    editError.value = e?.response?.data?.detail ?? t('common.error')
  }
}

function openPay(row: any) {
  payingRow.value = row
  payForm.amount = String(row.balance_due ?? row.total ?? '0')
  payForm.date = new Date().toISOString().slice(0, 10)
  payError.value = ''
}

async function submitPay() {
  if (!payingRow.value) return
  payError.value = ''
  const amt = Number(payForm.amount)
  if (!Number.isFinite(amt) || amt <= 0) {
    payError.value = 'Lütfen 0’dan büyük geçerli bir tutar girin.'
    return
  }
  try {
    await arap.payBill(payingRow.value.id, String(payForm.amount), payForm.date)
    payingRow.value = null
  } catch (e: any) {
    payError.value = e?.response?.data?.amount?.[0] ?? e?.response?.data?.detail ?? 'Ödeme kaydedilemedi.'
  }
}

async function sendDoc(id: number) {
  actionError.value = ''
  try {
    await arap.sendBill(id)
  } catch (e: any) {
    actionError.value = e?.response?.data?.detail ?? 'İşlem başarısız.'
  }
}

const statusLabels = computed<Record<string, string>>(() => ({
  draft: t('widgets.status.draft'),
  sent: t('widgets.status.sent'),
  partially_paid: t('widgets.status.partially_paid'),
  paid: t('widgets.status.paid'),
  cancelled: t('widgets.status.cancelled'),
}))

const columns = computed<ColumnDef[]>(() => [
  { key: 'party_name', label: t('common.vendor') },
  { key: 'due_date', label: t('common.dueDate') },
  { key: 'total', label: t('common.total') },
  { key: 'balance_due', label: t('common.balance') },
  { key: 'status', label: t('common.status') },
  { key: 'anomaly_warning', label: '', sortable: false, filterable: false },
  { key: 'actions', label: '', sortable: false, filterable: false },
])
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('bills.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('common.addNew') }}
      </button>
    </div>

    <PageInsights screen-key="bills" :widgets="['billing_trend','ap_aging','top_vendors']" :follow="arap.bills" />
    <p v-if="actionError" class="mt-3 text-sm text-red-600">{{ actionError }}</p>

    <div class="mt-6">
      <DataTable screen-key="bills" :columns="columns" :rows="arap.bills" show-edit @edit-row="openEdit">
        <template #due_date="{ row }">
          <span :class="{ 'text-red-600': row.is_overdue }">{{ row.due_date }}</span>
        </template>
        <template #status="{ row }">
          {{ statusLabels[row.status] }}
        </template>
        <template #anomaly_warning="{ row }">
          <span
            v-if="row.anomaly_warning"
            class="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-300"
            :title="row.anomaly_warning"
          >
            {{ t('bills.checkIt') }}
          </span>
        </template>
        <template #actions="{ row }">
          <button v-if="row.status === 'draft'" class="text-sm text-blue-600 hover:underline" @click="sendDoc(row.id)">
            {{ t('common.send') }}
          </button>
          <button
            v-else-if="row.status !== 'paid' && row.status !== 'cancelled'"
            type="button"
            class="text-xs font-medium text-blue-600 hover:underline"
            @click="openPay(row)"
          >
            {{ t('bills.recordPayment') }}
          </button>
        </template>
      </DataTable>
    </div>

    <!-- Create Bill Modal -->
    <AppModal v-if="showCreateModal" :title="t('common.createDraft')" @close="showCreateModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <select v-model.number="form.party" class="rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('common.selectVendor') }}</option>
            <option v-for="p in arap.parties" :key="p.id" :value="p.id">{{ p.name }}</option>
          </select>
          <input v-model="form.memo" :placeholder="t('common.description')" class="rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          <input v-model="form.issue_date" type="date" class="rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          <input v-model="form.due_date" type="date" class="rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div v-for="(line, i) in form.lines" :key="i" class="flex items-center gap-2">
          <input v-model="line.description" :placeholder="t('common.lineDescription')" class="flex-1 rounded border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          <input v-model="line.quantity" type="number" step="0.01" :placeholder="t('common.quantity')" class="w-20 rounded border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          <input v-model="line.unit_price" type="number" step="0.01" :placeholder="t('common.unitPrice')" class="w-24 rounded border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <button type="button" class="block text-sm text-blue-600 hover:underline" @click="addLine">{{ t('common.addLine') }}</button>
        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showCreateModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('common.createDraft') }}</button>
        </div>
      </form>
    </AppModal>

    <!-- Edit Bill Modal -->
    <AppModal v-if="editingRow" :title="t('common.edit')" @close="editingRow = null">
      <form class="space-y-3" @submit.prevent="submitEdit">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.dueDate') }}</label>
          <input v-model="editForm.due_date" type="date" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.description') }}</label>
          <input v-model="editForm.memo" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <p v-if="editError" class="text-sm text-red-600">{{ editError }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="editingRow = null">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('common.save') }}</button>
        </div>
      </form>
    </AppModal>

    <!-- Record Payment Modal -->
    <AppModal v-if="payingRow" :title="t('bills.recordPayment')" @close="payingRow = null">
      <form class="space-y-3" @submit.prevent="submitPay">
        <p class="text-xs text-neutral-500">{{ payingRow.party_name }} — {{ t('common.balance') }}: {{ payingRow.balance_due }}</p>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.amount') }}</label>
          <input v-model="payForm.amount" type="number" step="0.01" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.date') }}</label>
          <input v-model="payForm.date" type="date" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <p v-if="payError" class="text-sm text-red-600">{{ payError }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="payingRow = null">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('bills.recordPayment') }}</button>
        </div>
      </form>
    </AppModal>
  </section>
</template>
