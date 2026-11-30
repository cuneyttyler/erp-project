<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import PageInsights from '@/core/dashboard/PageInsights.vue'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'
import { useEntityStore } from '@/shared/stores/entity'

const { t } = useI18n()
const entity = useEntityStore()
onMounted(() => entity.fetchEntities())

const showModal = ref(false)
const editingId = ref<number | null>(null)
const form = reactive({ name: '', code: '', currency: 'TRY', is_active: true })
const error = ref('')

function openCreate() {
  editingId.value = null
  form.name = ''
  form.code = ''
  form.currency = 'TRY'
  form.is_active = true
  error.value = ''
  showModal.value = true
}

function openEdit(row: any) {
  editingId.value = row.id
  form.name = row.name ?? ''
  form.code = row.code ?? ''
  form.currency = row.currency ?? 'TRY'
  form.is_active = row.is_active ?? true
  error.value = ''
  showModal.value = true
}

async function submit() {
  error.value = ''
  if (!form.name.trim() || !form.code.trim()) return
  try {
    if (editingId.value) {
      await entity.updateEntity(editingId.value, { ...form })
    } else {
      await entity.createEntity({ ...form })
    }
    showModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.detail ?? 'Kayıt başarısız.'
  }
}

const columns = computed<ColumnDef[]>(() => [
  { key: 'code', label: t('common.code') },
  { key: 'name', label: t('entities.name') },
  { key: 'currency', label: t('common.currency') },
  { key: 'is_active', label: t('common.active'), type: 'boolean' },
])
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('entities.title') }}</h1>
        <p class="mt-1 text-sm text-neutral-500">{{ t('entities.subtitle') }}</p>
      </div>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('common.addNew') }}
      </button>
    </div>

    <PageInsights screen-key="entities" :widgets="['entity_comparison']" :follow="entity.entities" />

    <div class="mt-6">
      <DataTable screen-key="entities" :columns="columns" :rows="entity.entities" show-edit @edit-row="openEdit" />
    </div>

    <AppModal v-if="showModal" :title="editingId ? t('common.edit') : t('common.addNew')" @close="showModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('entities.name') }}</label>
          <input v-model="form.name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.code') }}</label>
            <input v-model="form.code" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.currency') }}</label>
            <input v-model="form.currency" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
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
