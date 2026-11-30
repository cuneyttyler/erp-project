<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import AppSidebar from '@/shared/components/AppSidebar.vue'
import { initGeoLocale, setLocale, SUPPORTED_LOCALES } from '@/shared/i18n'
import { useAuthStore } from '@/shared/stores/auth'
import { useEntityStore } from '@/shared/stores/entity'

// The persistent app shell (technical.md §10.1): a collapsible left sidebar
// (AppSidebar.vue) for navigation -- including the AI assistant, which is a
// full page reached from there rather than a button up here -- + a slim top
// bar for entity/locale/logout + the router-view where pages render.
const auth = useAuthStore()
const entity = useEntityStore()
const router = useRouter()
const route = useRoute()
const { t, locale } = useI18n()

// REQ-CORE-ENT-001: load the tenant's entities once a session exists, so
// the header switcher (and every GL/AR/AP screen reading
// entity.currentEntityId) has real data before the user navigates anywhere.
watch(
  () => auth.isAuthenticated,
  (loggedIn) => {
    if (loggedIn) entity.fetchEntities()
  },
  { immediate: true },
)

const showNewEntityForm = ref(false)
const newEntityName = ref('')
const newEntityCode = ref('')

async function createEntity() {
  if (!newEntityName.value.trim() || !newEntityCode.value.trim()) return
  const created = await entity.createEntity({ name: newEntityName.value, code: newEntityCode.value })
  entity.setCurrentEntity(created.id)
  newEntityName.value = ''
  newEntityCode.value = ''
  showNewEntityForm.value = false
}

onMounted(() => {
  void initGeoLocale()
})

async function logout() {
  await auth.logout()
  router.push({ name: 'home' })
}
</script>

<template>
  <!-- A "bare" route (the public homepage) brings its own layout: no
       sidebar, no app header, and it scrolls as one page. -->
  <div v-if="route.meta.bare" class="h-full overflow-y-auto bg-white dark:bg-neutral-950">
    <RouterView />
  </div>

  <div v-else class="flex h-screen overflow-hidden bg-white dark:bg-neutral-950">
    <AppSidebar v-if="auth.isAuthenticated" />

    <div class="flex min-h-0 flex-1 flex-col overflow-hidden">
      <header
        class="flex items-center justify-end gap-3 border-b border-neutral-200 bg-white px-4 py-3 dark:border-neutral-800 dark:bg-neutral-900"
      >
        <div v-if="auth.isAuthenticated && entity.entities.length > 0" class="relative flex items-center gap-1">
          <select
            class="rounded border border-neutral-300 bg-transparent px-2 py-1 text-sm dark:border-neutral-700"
            :value="entity.currentEntityId"
            @change="entity.setCurrentEntity(Number(($event.target as HTMLSelectElement).value))"
          >
            <option v-for="e in entity.entities" :key="e.id" :value="e.id">{{ e.code }} — {{ e.name }}</option>
          </select>
          <button
            class="rounded px-1.5 py-1 text-sm text-neutral-500 hover:bg-neutral-100 dark:hover:bg-neutral-800"
            :title="t('header.newEntity')"
            @click="showNewEntityForm = !showNewEntityForm"
          >
            +
          </button>
          <div
            v-if="showNewEntityForm"
            class="absolute right-0 top-full z-30 mt-1 w-56 space-y-1 rounded border border-neutral-200 bg-white p-2 shadow-lg dark:border-neutral-700 dark:bg-neutral-900"
          >
            <input
              v-model="newEntityName"
              :placeholder="t('header.entityName')"
              class="w-full rounded border border-neutral-300 px-2 py-1 text-xs dark:border-neutral-700 dark:bg-neutral-800"
            />
            <input
              v-model="newEntityCode"
              :placeholder="t('header.entityCode')"
              class="w-full rounded border border-neutral-300 px-2 py-1 text-xs dark:border-neutral-700 dark:bg-neutral-800"
            />
            <button
              class="w-full rounded bg-blue-600 px-2 py-1 text-xs font-medium text-white hover:bg-blue-700"
              @click="createEntity"
            >
              {{ t('common.create') }}
            </button>
          </div>
        </div>

        <span
          v-if="auth.isAuthenticated && auth.user?.tenant?.is_in_trial"
          class="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
        >
          {{ t('setup.trialHeaderBadge', { date: auth.user.tenant.trial_ends_on }) }}
        </span>

        <select
          aria-label="Language"
          class="rounded border border-neutral-300 bg-transparent px-2 py-1 text-sm dark:border-neutral-700"
          :value="locale"
          @change="setLocale(($event.target as HTMLSelectElement).value)"
        >
          <option v-for="opt in SUPPORTED_LOCALES" :key="opt.code" :value="opt.code">
            {{ opt.code.toUpperCase() }}
          </option>
        </select>

        <button
          v-if="auth.isAuthenticated"
          class="text-sm text-neutral-500 hover:text-neutral-900 dark:hover:text-neutral-100"
          @click="logout"
        >
          {{ t('auth.logout') }}
        </button>
      </header>

      <main
        class="min-h-0 flex-1 bg-neutral-50 dark:bg-neutral-950"
        :class="route.name === 'assistant' ? 'overflow-hidden' : 'overflow-y-auto'"
      >
        <RouterView />
      </main>
    </div>
  </div>
</template>
