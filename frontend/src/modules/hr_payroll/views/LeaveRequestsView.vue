<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useHrPayrollStore, type LeaveType } from '@/modules/hr_payroll/stores/hrPayroll'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'

const { t } = useI18n()
const hrPayroll = useHrPayrollStore()

onMounted(() => {
  hrPayroll.fetchEmployees()
  hrPayroll.fetchLeaveRequests()
})

const showModal = ref(false)
const form = reactive({
  employee: null as number | null,
  leave_type: 'annual' as LeaveType,
  start_date: new Date().toISOString().slice(0, 10),
  end_date: new Date().toISOString().slice(0, 10),
  reason: '',
})
const error = ref('')
const actionError = ref('')

function openCreate() {
  form.employee = null
  form.leave_type = 'annual'
  form.start_date = new Date().toISOString().slice(0, 10)
  form.end_date = new Date().toISOString().slice(0, 10)
  form.reason = ''
  error.value = ''
  showModal.value = true
}

async function submit() {
  error.value = ''
  if (form.employee === null) {
    error.value = t('leave.errors.employee')
    return
  }
  try {
    await hrPayroll.createLeaveRequest({ ...form, employee: form.employee })
    showModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.detail ?? t('leave.errors.create')
  }
}

async function approve(id: number) {
  actionError.value = ''
  try {
    await hrPayroll.approveLeaveRequest(id)
  } catch (e: any) {
    actionError.value = e?.response?.data?.detail ?? t('leave.errors.approve')
  }
}

async function reject(id: number) {
  actionError.value = ''
  try {
    await hrPayroll.rejectLeaveRequest(id)
  } catch (e: any) {
    actionError.value = e?.response?.data?.detail ?? t('leave.errors.reject')
  }
}

const statusLabels = computed<Record<string, string>>(() => ({
  pending: t('widgets.status.pending'),
  approved: t('widgets.status.approved'),
  rejected: t('widgets.status.rejected'),
}))
const leaveTypeLabels = computed<Record<string, string>>(() => ({
  annual: t('widgets.status.annual'),
  sick: t('widgets.status.sick'),
}))

const columns = computed<ColumnDef[]>(() => [
  { key: 'employee_name', label: t('common.employee') },
  { key: 'leave_type', label: t('common.type'), formatter: (row) => leaveTypeLabels.value[row.leave_type] ?? row.leave_type },
  { key: 'start_date', label: t('common.start') },
  { key: 'end_date', label: t('common.end') },
  { key: 'days', label: t('common.days'), type: 'number' },
  { key: 'status', label: t('common.status') },
  { key: 'actions', label: '', sortable: false, filterable: false },
])
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('leave.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('leave.create') }}
      </button>
    </div>

    <PageInsights screen-key="leave-requests" :widgets="['leave_days_trend']" :follow="hrPayroll.leaveRequests" />
    <p v-if="actionError" class="mt-2 text-sm text-red-600">{{ actionError }}</p>

    <div class="mt-6">
      <DataTable screen-key="leave-requests" :columns="columns" :rows="hrPayroll.leaveRequests">
        <template #status="{ row }">{{ statusLabels[row.status] }}</template>
        <template #actions="{ row }">
          <div v-if="row.status === 'pending'" class="flex items-center gap-1.5">
            <button class="rounded bg-blue-600 px-2 py-1 text-xs font-medium text-white hover:bg-blue-700" @click="approve(row.id)">{{ t('common.approve') }}</button>
            <button class="rounded bg-neutral-200 px-2 py-1 text-xs font-medium text-neutral-800 hover:bg-neutral-300 dark:bg-neutral-700 dark:text-neutral-100" @click="reject(row.id)">{{ t('common.reject') }}</button>
          </div>
        </template>
      </DataTable>
    </div>

    <AppModal v-if="showModal" :title="t('leave.create')" @close="showModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.employee') }}</label>
          <select v-model.number="form.employee" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('common.selectEmployee') }}</option>
            <option v-for="e in hrPayroll.employees" :key="e.id" :value="e.id">{{ e.first_name }} {{ e.last_name }}</option>
          </select>
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.type') }}</label>
          <select v-model="form.leave_type" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option value="annual">{{ t('widgets.status.annual') }}</option>
            <option value="sick">{{ t('widgets.status.sick') }}</option>
          </select>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.start') }}</label>
            <input v-model="form.start_date" type="date" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.end') }}</label>
            <input v-model="form.end_date" type="date" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.description') }}</label>
          <input v-model="form.reason" :placeholder="t('common.description')" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('leave.create') }}</button>
        </div>
      </form>
    </AppModal>
  </section>
</template>
