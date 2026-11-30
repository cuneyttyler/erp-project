<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import { useHrPayrollStore } from '@/modules/hr_payroll/stores/hrPayroll'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'

const { t } = useI18n()
const hrPayroll = useHrPayrollStore()
onMounted(() => hrPayroll.fetchEmployees())

const showModal = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({
  first_name: '',
  last_name: '',
  position: '',
  department: '',
  hire_date: new Date().toISOString().slice(0, 10),
  monthly_gross_salary: '',
  is_active: true,
})
const error = ref('')

function openCreate() {
  editingId.value = null
  form.first_name = ''
  form.last_name = ''
  form.position = ''
  form.department = ''
  form.hire_date = new Date().toISOString().slice(0, 10)
  form.monthly_gross_salary = ''
  form.is_active = true
  error.value = ''
  showModal.value = true
}

function openEdit(row: any) {
  editingId.value = row.id
  form.first_name = row.first_name ?? ''
  form.last_name = row.last_name ?? ''
  form.position = row.position ?? ''
  form.department = row.department ?? ''
  form.hire_date = row.hire_date ?? new Date().toISOString().slice(0, 10)
  form.monthly_gross_salary = String(row.monthly_gross_salary ?? '')
  form.is_active = row.is_active ?? true
  error.value = ''
  showModal.value = true
}

async function submit() {
  error.value = ''
  if (!form.first_name.trim() || !form.last_name.trim() || !form.monthly_gross_salary) {
    error.value = t('employees.errors.required')
    return
  }
  try {
    if (editingId.value) {
      await hrPayroll.updateEmployee(editingId.value, { ...form })
    } else {
      await hrPayroll.createEmployee({ ...form })
    }
    showModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.detail ?? t('employees.errors.create')
  }
}

const columns = computed<ColumnDef[]>(() => [
  { key: 'first_name', label: t('employees.firstName'), editable: true },
  { key: 'last_name', label: t('employees.lastName'), editable: true },
  { key: 'position', label: t('employees.position'), editable: true },
  { key: 'department', label: t('employees.department'), editable: true },
  { key: 'monthly_gross_salary', label: t('employees.grossSalary'), type: 'number', editable: true },
  { key: 'is_active', label: t('common.active'), type: 'boolean', editable: true },
])

async function onCellEdit({ row, column, value }: { row: any; column: string; value: any }) {
  await hrPayroll.updateEmployee(row.id, { [column]: value })
}
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('employees.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('common.addNew') }}
      </button>
    </div>

    <PageInsights screen-key="employees" :widgets="['headcount_by_department','salary_by_department']" :follow="hrPayroll.employees" />

    <div class="mt-6">
      <DataTable screen-key="employees" :columns="columns" :rows="hrPayroll.employees" show-edit @cell-edit="onCellEdit" @edit-row="openEdit" />
    </div>

    <AppModal v-if="showModal" :title="editingId ? t('common.edit') : t('common.addNew')" @close="showModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('employees.firstName') }}</label>
            <input v-model="form.first_name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('employees.lastName') }}</label>
            <input v-model="form.last_name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('employees.position') }}</label>
            <input v-model="form.position" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('employees.department') }}</label>
            <input v-model="form.department" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.date') }}</label>
            <input v-model="form.hire_date" type="date" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('employees.grossSalary') }}</label>
            <input v-model="form.monthly_gross_salary" type="number" step="0.01" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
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
