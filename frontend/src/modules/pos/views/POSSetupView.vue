<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { useInventoryStore } from '@/modules/inventory/stores/inventory'
import { usePOSStore } from '@/modules/pos/stores/pos'
import AppModal from '@/shared/components/AppModal.vue'
import DataTable, { type ColumnDef } from '@/shared/components/DataTable.vue'
import { useEntityStore } from '@/shared/stores/entity'

const { t } = useI18n()
const pos = usePOSStore()
const entity = useEntityStore()
const inventory = useInventoryStore()

onMounted(() => {
  pos.fetchStores()
  pos.fetchTills()
  entity.fetchEntities()
  inventory.fetchWarehouses()
})

const showStoreModal = ref(false)
const storeForm = reactive({ entity: null as number | null, warehouse: null as number | null, code: '', name: '' })
async function createStore() {
  if (storeForm.entity === null || storeForm.warehouse === null || !storeForm.code.trim() || !storeForm.name.trim()) return
  await pos.createStore({ entity: storeForm.entity, warehouse: storeForm.warehouse, code: storeForm.code, name: storeForm.name })
  storeForm.code = ''
  storeForm.name = ''
  showStoreModal.value = false
}

const showTillModal = ref(false)
const tillForm = reactive({ store: null as number | null, code: '', name: '' })
async function createTill() {
  if (tillForm.store === null || !tillForm.code.trim() || !tillForm.name.trim()) return
  await pos.createTill({ store: tillForm.store, code: tillForm.code, name: tillForm.name })
  tillForm.code = ''
  tillForm.name = ''
  showTillModal.value = false
}

const storeColumns = computed<ColumnDef[]>(() => [
  { key: 'code', label: t('common.code') },
  { key: 'name', label: t('common.store') },
  { key: 'entity_code', label: t('common.company') },
  { key: 'warehouse_code', label: t('common.warehouse') },
  { key: 'is_active', label: t('common.active'), type: 'boolean' },
])
const tillColumns = computed<ColumnDef[]>(() => [
  { key: 'store_code', label: t('common.store') },
  { key: 'code', label: t('common.code') },
  { key: 'name', label: t('common.till') },
  { key: 'is_active', label: t('common.active'), type: 'boolean' },
])
</script>

<template>
  <section class="p-8">
    <h1 class="text-xl font-semibold text-neutral-900 dark:text-neutral-100">{{ t('posSetup.title') }}</h1>

    <div class="mt-6 flex items-center justify-between">
      <h2 class="text-sm font-semibold text-neutral-700 dark:text-neutral-300">{{ t('posSetup.stores') }}</h2>
      <button type="button" class="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700" @click="showStoreModal = true">
        + {{ t('common.addNew') }}
      </button>
    </div>
    <div class="mt-3">
      <DataTable screen-key="pos-stores" :columns="storeColumns" :rows="pos.stores" />
    </div>

    <div class="mt-8 flex items-center justify-between">
      <h2 class="text-sm font-semibold text-neutral-700 dark:text-neutral-300">{{ t('posSetup.tills') }}</h2>
      <button type="button" class="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700" @click="showTillModal = true">
        + {{ t('common.addNew') }}
      </button>
    </div>
    <div class="mt-3">
      <DataTable screen-key="pos-tills" :columns="tillColumns" :rows="pos.tills" />
    </div>

    <AppModal v-if="showStoreModal" :title="t('posSetup.stores')" @close="showStoreModal = false">
      <form class="space-y-3" @submit.prevent="createStore">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.company') }}</label>
          <select v-model.number="storeForm.entity" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('common.select') }}</option>
            <option v-for="e in entity.entities" :key="e.id" :value="e.id">{{ e.code }} — {{ e.name }}</option>
          </select>
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.warehouse') }}</label>
          <select v-model.number="storeForm.warehouse" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('common.select') }}</option>
            <option v-for="w in inventory.warehouses" :key="w.id" :value="w.id">{{ w.code }} — {{ w.name }}</option>
          </select>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.code') }}</label>
            <input v-model="storeForm.code" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('posSetup.storeName') }}</label>
            <input v-model="storeForm.name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showStoreModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('common.add') }}</button>
        </div>
      </form>
    </AppModal>

    <AppModal v-if="showTillModal" :title="t('posSetup.tills')" @close="showTillModal = false">
      <form class="space-y-3" @submit.prevent="createTill">
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('common.store') }}</label>
          <select v-model.number="tillForm.store" class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option :value="null" disabled>{{ t('common.select') }}</option>
            <option v-for="s in pos.stores" :key="s.id" :value="s.id">{{ s.code }} — {{ s.name }}</option>
          </select>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('common.code') }}</label>
            <input v-model="tillForm.code" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('posSetup.tillName') }}</label>
            <input v-model="tillForm.name" required class="w-full rounded border border-neutral-300 px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showTillModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" class="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700">{{ t('common.add') }}</button>
        </div>
      </form>
    </AppModal>
  </section>
</template>
