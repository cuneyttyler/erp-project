<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { apiClient } from '@/shared/api/client'

interface TrafficStats {
  days: number
  summary: { total_visits: number; unique_visitors: number; today_visits: number; countries_count: number }
  by_day: { date: string; visits: number; unique: number }[]
  by_hour: { hour: string; visits: number }[]
  by_country: { country: string; visits: number }[]
  top_paths: { path: string; visits: number }[]
  recent: { created_at: string; path: string; country: string; referrer: string }[]
}

const days = ref(7)
const loading = ref(false)
const error = ref('')
const stats = ref<TrafficStats | null>(null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const { data } = await apiClient.get<TrafficStats>('core/analytics/traffic/', { params: { days: days.value } })
    stats.value = data
  } catch (err: unknown) {
    error.value = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to load traffic.'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-base font-semibold text-neutral-900 dark:text-white">Incoming Website Traffic</h2>
        <p class="text-xs text-neutral-500 dark:text-neutral-400">Admin-only view of visits by time, country, and page.</p>
      </div>
      <div class="flex items-center gap-2">
        <select
          v-model.number="days"
          class="rounded-lg border border-neutral-300 bg-white px-3 py-1.5 text-xs dark:border-neutral-700 dark:bg-neutral-900"
          @change="load"
        >
          <option :value="1">Last 24h</option>
          <option :value="7">Last 7 days</option>
          <option :value="30">Last 30 days</option>
          <option :value="90">Last 90 days</option>
        </select>
        <button
          type="button"
          class="rounded-lg border border-neutral-300 px-3 py-1.5 text-xs font-medium hover:bg-neutral-50 dark:border-neutral-700 dark:hover:bg-neutral-800"
          @click="load"
        >
          Refresh
        </button>
      </div>
    </div>

    <p v-if="error" class="rounded-lg bg-red-50 p-3 text-xs text-red-700 dark:bg-red-950/40 dark:text-red-300">{{ error }}</p>
    <p v-else-if="loading && !stats" class="text-sm text-neutral-500">Loading traffic...</p>

    <template v-if="stats">
      <div class="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div class="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          <div class="text-xs text-neutral-500">Total Visits</div>
          <div class="mt-1 text-2xl font-bold">{{ stats.summary.total_visits }}</div>
        </div>
        <div class="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          <div class="text-xs text-neutral-500">Unique Visitors</div>
          <div class="mt-1 text-2xl font-bold">{{ stats.summary.unique_visitors }}</div>
        </div>
        <div class="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          <div class="text-xs text-neutral-500">Today</div>
          <div class="mt-1 text-2xl font-bold">{{ stats.summary.today_visits }}</div>
        </div>
        <div class="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          <div class="text-xs text-neutral-500">Countries</div>
          <div class="mt-1 text-2xl font-bold">{{ stats.summary.countries_count }}</div>
        </div>
      </div>

      <div class="grid gap-4 md:grid-cols-2">
        <div class="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          <h3 class="mb-3 text-sm font-semibold">By Country</h3>
          <div v-if="!stats.by_country.length" class="text-xs text-neutral-500">No data yet.</div>
          <ul v-else class="space-y-1.5 text-xs">
            <li v-for="c in stats.by_country" :key="c.country" class="flex justify-between">
              <span class="font-medium">{{ c.country }}</span>
              <span class="text-neutral-500">{{ c.visits }}</span>
            </li>
          </ul>
        </div>

        <div class="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          <h3 class="mb-3 text-sm font-semibold">Top Pages</h3>
          <div v-if="!stats.top_paths.length" class="text-xs text-neutral-500">No data yet.</div>
          <ul v-else class="space-y-1.5 text-xs">
            <li v-for="p in stats.top_paths" :key="p.path" class="flex justify-between gap-2">
              <span class="truncate font-mono">{{ p.path }}</span>
              <span class="shrink-0 text-neutral-500">{{ p.visits }}</span>
            </li>
          </ul>
        </div>
      </div>

      <div class="grid gap-4 md:grid-cols-2">
        <div class="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          <h3 class="mb-3 text-sm font-semibold">Daily Visits</h3>
          <div v-if="!stats.by_day.length" class="text-xs text-neutral-500">No data yet.</div>
          <ul v-else class="space-y-1 text-xs">
            <li v-for="d in stats.by_day" :key="d.date" class="flex justify-between">
              <span>{{ d.date }}</span>
              <span class="text-neutral-500">{{ d.visits }} ({{ d.unique }} unique)</span>
            </li>
          </ul>
        </div>

        <div class="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
          <h3 class="mb-3 text-sm font-semibold">Last 24h by Hour</h3>
          <div v-if="!stats.by_hour.length" class="text-xs text-neutral-500">No data yet.</div>
          <ul v-else class="space-y-1 text-xs">
            <li v-for="h in stats.by_hour" :key="h.hour" class="flex justify-between">
              <span>{{ h.hour }}</span>
              <span class="text-neutral-500">{{ h.visits }}</span>
            </li>
          </ul>
        </div>
      </div>

      <div class="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
        <h3 class="mb-3 text-sm font-semibold">Recent Visits</h3>
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs">
            <thead class="border-b border-neutral-200 text-neutral-500 dark:border-neutral-800">
              <tr>
                <th class="py-2 pr-3">Time</th>
                <th class="py-2 pr-3">Country</th>
                <th class="py-2 pr-3">Path</th>
                <th class="py-2">Referrer</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(r, i) in stats.recent" :key="i" class="border-b border-neutral-100 dark:border-neutral-800/60">
                <td class="py-1.5 pr-3 whitespace-nowrap">{{ new Date(r.created_at).toLocaleString() }}</td>
                <td class="py-1.5 pr-3 font-medium">{{ r.country }}</td>
                <td class="py-1.5 pr-3 font-mono">{{ r.path }}</td>
                <td class="py-1.5 truncate max-w-xs text-neutral-500">{{ r.referrer || '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
  </div>
</template>
