<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { useCatalogStore } from '@/core/stores/catalog'
import { useManufacturingStore, type BOMLineInput } from '@/modules/manufacturing/stores/manufacturing'
import AppModal from '@/shared/components/AppModal.vue'

const { t } = useI18n()
const manufacturing = useManufacturingStore()
const catalog = useCatalogStore()

onMounted(() => {
  manufacturing.fetchBOMs()
  catalog.fetchItems()
})

const showCreateModal = ref(false)
const form = reactive({
  item: null as number | null,
  name: '',
  lines: [{ component_item: null as number | null, quantity_per: '1' }],
})
const error = ref('')

function openCreate() {
  error.value = ''
  form.item = null
  form.name = ''
  form.lines = [{ component_item: null, quantity_per: '1' }]
  showCreateModal.value = true
}

function addLine() {
  form.lines.push({ component_item: null, quantity_per: '1' })
}

async function submit() {
  error.value = ''
  if (form.item === null || !form.name.trim()) {
    error.value = t('boms.errors.required')
    return
  }
  try {
    const lines: BOMLineInput[] = form.lines
      .filter((l) => l.component_item !== null)
      .map((l) => ({ component_item: l.component_item as number, quantity_per: l.quantity_per }))
    await manufacturing.createBOM(form.item, form.name, lines)
    showCreateModal.value = false
  } catch (e: any) {
    error.value = e?.response?.data?.lines?.[0] ?? e?.response?.data?.detail ?? t('boms.errors.create')
  }
}
</script>

<template>
  <section class="p-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('boms.title') }}</h1>
      <button
        type="button"
        class="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700"
        @click="openCreate"
      >
        + {{ t('boms.create') }}
      </button>
    </div>

    <div class="mt-6 max-w-3xl space-y-3">
      <div v-for="bom in manufacturing.boms" :key="bom.id" class="rounded border border-neutral-200 p-3 text-sm dark:border-neutral-800">
        <p class="font-medium text-neutral-900 dark:text-neutral-100">{{ bom.item_sku }} — {{ bom.name }}</p>
        <ul class="mt-1 text-neutral-500">
          <li v-for="line in bom.lines" :key="line.id">{{ line.component_sku }} x{{ line.quantity_per }}</li>
        </ul>
      </div>
    </div>

    <AppModal v-if="showCreateModal" :title="t('boms.create')" @close="showCreateModal = false">
      <form class="space-y-3" @submit.prevent="submit">
        <div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <select v-model.number="form.item" class="rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('boms.selectProduct') }}</option>
            <option v-for="it in catalog.items" :key="it.id" :value="it.id">{{ it.sku }} — {{ it.name }}</option>
          </select>
          <input v-model="form.name" :placeholder="t('boms.name')" class="rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div v-for="(line, i) in form.lines" :key="i" class="flex items-center gap-2">
          <select v-model.number="line.component_item" class="min-w-0 flex-1 rounded border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('boms.selectComponent') }}</option>
            <option v-for="it in catalog.items" :key="it.id" :value="it.id">{{ it.sku }} — {{ it.name }}</option>
          </select>
          <input v-model="line.quantity_per" type="number" step="0.0001" :placeholder="t('boms.perUnit')" class="w-28 rounded border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <button type="button" class="block text-sm text-blue-600 hover:underline" @click="addLine">{{ t('boms.addComponent') }}</button>
        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showCreateModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('boms.create') }}</button>
        </div>
      </form>
    </AppModal>
  </section>
</template>
