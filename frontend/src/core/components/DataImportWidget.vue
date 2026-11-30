<script setup lang="ts">
import { ArrowUpTrayIcon, CheckCircleIcon, DocumentTextIcon } from '@heroicons/vue/24/outline'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { apiClient } from '@/shared/api/client'

interface SourceInfo {
  key: string
  label: string
  sample_csv: string
  countries?: string[]
}

interface ImportResult {
  source: string
  data_type: string
  dry_run: boolean
  total_rows: number
  created: number
  updated: number
  skipped: number
  errors: string[]
  warnings?: string[]
  preview: Record<string, string>[]
  llm_mapping?: {
    data_type: string
    mapping: Record<string, string>
    notes?: string
    model?: string
  } | null
  tables_imported?: {
    table: string
    data_type: string
    total_rows: number
    created: number
    updated: number
    skipped: number
  }[]
}

const props = withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })
const emit = defineEmits<{ imported: [result: ImportResult] }>()

const { t } = useI18n()

const sources = ref<SourceInfo[]>([
  { key: 'logo', label: 'Logo (Tiger / GO / Netsis)', sample_csv: '' },
  { key: 'netsis', label: 'Netsis', sample_csv: '' },
  { key: 'mikro', label: 'Mikro (Run / Jump / Fly)', sample_csv: '' },
  { key: 'sap_b1', label: 'SAP Business One', sample_csv: '' },
  { key: 'excel_csv', label: 'Excel / CSV', sample_csv: '' },
])

const selectedSource = ref('logo')
const dataType = ref<'auto' | 'parties' | 'items' | 'accounts'>('auto')
const importMode = ref<'file' | 'database'>('file')
const rawText = ref('')
const selectedFile = ref<File | null>(null)
const dbUrl = ref('')
const dbType = ref<'postgresql' | 'mssql' | 'mysql' | 'sqlite'>('postgresql')
const dbHost = ref('')
const dbPort = ref('')
const dbName = ref('')
const dbUser = ref('')
const dbPassword = ref('')
const isImporting = ref(false)
const errorMessage = ref('')
const result = ref<ImportResult | null>(null)

const internationalSources = computed(() => sources.value.filter((s) => !s.countries?.length))
const localSources = computed(() => sources.value.filter((s) => s.countries?.length))
const currentSource = computed(() => sources.value.find((s) => s.key === selectedSource.value))

onMounted(async () => {
  try {
    const { data } = await apiClient.get<{ sources: SourceInfo[] }>('core/onboarding/import/')
    if (data.sources?.length) sources.value = data.sources
  } catch {
    // Fallback list is already populated
  }
})

function handleFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0] ?? null
  selectedFile.value = file
  if (file) {
    result.value = null
    errorMessage.value = ''
  }
}

function loadSample() {
  if (currentSource.value?.sample_csv) {
    rawText.value = currentSource.value.sample_csv
    selectedFile.value = null
    result.value = null
    errorMessage.value = ''
  }
}

async function submitImport() {
  errorMessage.value = ''
  result.value = null
  if (importMode.value === 'database') {
    if (!dbUrl.value.trim() && !dbHost.value.trim()) {
      errorMessage.value = t('dataImport.db.missingTarget')
      return
    }
  } else if (!selectedFile.value && !rawText.value.trim()) {
    errorMessage.value = t('dataImport.errors.emptyInput')
    return
  }

  isImporting.value = true
  try {
    let responseData: ImportResult
    if (importMode.value === 'database') {
      const { data } = await apiClient.post<ImportResult>('core/onboarding/import/', {
        source: selectedSource.value,
        data_type: dataType.value,
        db_url: dbUrl.value.trim(),
        db_type: dbType.value,
        db_host: dbHost.value.trim(),
        db_port: dbPort.value.trim(),
        db_name: dbName.value.trim(),
        db_user: dbUser.value.trim(),
        db_password: dbPassword.value,
      })
      responseData = data
    } else if (selectedFile.value) {
      const form = new FormData()
      form.append('source', selectedSource.value)
      form.append('data_type', dataType.value)
      form.append('file', selectedFile.value)
      const { data } = await apiClient.post<ImportResult>('core/onboarding/import/', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      responseData = data
    } else {
      const { data } = await apiClient.post<ImportResult>('core/onboarding/import/', {
        source: selectedSource.value,
        data_type: dataType.value,
        raw_text: rawText.value,
      })
      responseData = data
    }
    result.value = responseData
    emit('imported', responseData)
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    errorMessage.value = detail || t('dataImport.errors.failed')
  } finally {
    isImporting.value = false
  }
}
</script>

<template>
  <div class="space-y-4">
    <!-- Source Software Selector -->
    <div class="flex justify-center">
      <select
        v-model="selectedSource"
        class="w-full max-w-md rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-900"
      >
        <optgroup :label="t('dataImport.sourceGroups.international')">
          <option v-for="src in internationalSources" :key="src.key" :value="src.key">{{ src.label }}</option>
        </optgroup>
        <optgroup v-if="localSources.length" :label="t('dataImport.sourceGroups.local')">
          <option v-for="src in localSources" :key="src.key" :value="src.key">
            {{ src.label }} ({{ src.countries?.join(', ') }})
          </option>
        </optgroup>
      </select>
    </div>

    <!-- Data Type & Sample Helper -->
    <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
      <div class="flex items-center gap-2">
        <label class="text-neutral-500 dark:text-neutral-400">{{ t('dataImport.dataTypeLabel') }}</label>
        <select
          v-model="dataType"
          class="rounded-md border border-neutral-300 bg-white px-2.5 py-1 text-xs dark:border-neutral-700 dark:bg-neutral-900"
        >
          <option value="auto">{{ t('dataImport.types.auto') }}</option>
          <option value="parties">{{ t('dataImport.types.parties') }}</option>
          <option value="items">{{ t('dataImport.types.items') }}</option>
          <option value="accounts">{{ t('dataImport.types.accounts') }}</option>
        </select>
      </div>

      <button
        v-if="importMode === 'file' && currentSource?.sample_csv"
        type="button"
        :title="t('dataImport.loadSampleHint')"
        class="inline-flex items-center gap-1 rounded-md border border-blue-200 bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100 dark:border-blue-800 dark:bg-blue-950/50 dark:text-blue-300"
        @click="loadSample"
      >
        <DocumentTextIcon class="h-3.5 w-3.5" />
        {{ t('dataImport.loadSample') }}
      </button>
    </div>

    <!-- Mode Switch: File / Paste vs Direct Database Connection -->
    <div class="flex gap-2 border-b border-neutral-200 pb-2 text-xs dark:border-neutral-800">
      <button
        type="button"
        class="rounded-md px-3 py-1.5 font-medium transition"
        :class="
          importMode === 'file'
            ? 'bg-neutral-900 text-white dark:bg-white dark:text-neutral-900'
            : 'bg-neutral-100 text-neutral-600 hover:bg-neutral-200 dark:bg-neutral-800 dark:text-neutral-300'
        "
        @click="importMode = 'file'"
      >
        {{ t('dataImport.modes.file') }}
      </button>
      <button
        type="button"
        class="rounded-md px-3 py-1.5 font-medium transition"
        :class="
          importMode === 'database'
            ? 'bg-neutral-900 text-white dark:bg-white dark:text-neutral-900'
            : 'bg-neutral-100 text-neutral-600 hover:bg-neutral-200 dark:bg-neutral-800 dark:text-neutral-300'
        "
        @click="importMode = 'database'"
      >
        {{ t('dataImport.modes.database') }}
      </button>
    </div>

    <template v-if="importMode === 'file'">
      <!-- Centered Text Field for Pasting Export Data -->
      <textarea
        v-model="rawText"
        :rows="props.compact ? 4 : 6"
        :placeholder="t('dataImport.pastePlaceholder')"
        class="w-full rounded-xl border border-neutral-300 bg-white px-3.5 py-2.5 font-mono text-xs text-neutral-800 shadow-inner focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-100"
      />

      <!-- File Upload + Import Action -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <label
          class="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-dashed border-neutral-300 px-3 py-2 text-xs text-neutral-600 hover:border-blue-500 hover:text-blue-600 dark:border-neutral-700 dark:text-neutral-300"
        >
          <ArrowUpTrayIcon class="h-4 w-4" />
          <span>{{ selectedFile ? selectedFile.name : t('dataImport.uploadFile') }}</span>
          <input type="file" accept=".csv,.tsv,.txt,.json,.xlsx" class="hidden" @change="handleFileChange" />
        </label>

        <button
          type="button"
          :disabled="isImporting"
          class="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 disabled:opacity-50"
          @click="submitImport"
        >
          {{ isImporting ? t('dataImport.importing') : t('dataImport.importBtn') }}
        </button>
      </div>
    </template>

    <template v-else>
      <div class="space-y-3 rounded-xl border border-neutral-200 bg-neutral-50/70 p-4 text-xs dark:border-neutral-800 dark:bg-neutral-900/50">
        <div>
          <label class="mb-1 block font-medium text-neutral-600 dark:text-neutral-400">
            {{ t('dataImport.db.urlLabel') }}
          </label>
          <input
            v-model="dbUrl"
            type="text"
            :placeholder="t('dataImport.db.urlPlaceholder')"
            class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 font-mono text-xs text-neutral-900 focus:border-blue-500 focus:outline-none dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
          />
        </div>

        <div class="grid gap-3 sm:grid-cols-3">
          <div>
            <label class="mb-1 block font-medium text-neutral-600 dark:text-neutral-400">{{ t('dataImport.db.typeLabel') }}</label>
            <select
              v-model="dbType"
              class="w-full rounded-lg border border-neutral-300 bg-white px-2.5 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            >
              <option value="postgresql">PostgreSQL</option>
              <option value="mssql">SQL Server (MSSQL)</option>
              <option value="mysql">MySQL / MariaDB</option>
              <option value="sqlite">SQLite</option>
            </select>
          </div>
          <div>
            <label class="mb-1 block font-medium text-neutral-600 dark:text-neutral-400">{{ t('dataImport.db.hostLabel') }}</label>
            <input
              v-model="dbHost"
              type="text"
              placeholder="localhost"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>
          <div>
            <label class="mb-1 block font-medium text-neutral-600 dark:text-neutral-400">{{ t('dataImport.db.portLabel') }}</label>
            <input
              v-model="dbPort"
              type="text"
              placeholder="5432"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>
          <div>
            <label class="mb-1 block font-medium text-neutral-600 dark:text-neutral-400">{{ t('dataImport.db.nameLabel') }}</label>
            <input
              v-model="dbName"
              type="text"
              placeholder="erp_db"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>
          <div>
            <label class="mb-1 block font-medium text-neutral-600 dark:text-neutral-400">{{ t('dataImport.db.userLabel') }}</label>
            <input
              v-model="dbUser"
              type="text"
              placeholder="postgres"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>
          <div>
            <label class="mb-1 block font-medium text-neutral-600 dark:text-neutral-400">{{ t('dataImport.db.passwordLabel') }}</label>
            <input
              v-model="dbPassword"
              type="password"
              autocomplete="off"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>
        </div>

        <div class="flex flex-wrap items-center justify-between gap-3">
          <span class="text-[11px] text-neutral-500 dark:text-neutral-400">
            {{ t('dataImport.db.wholeDbHint') }}
          </span>
          <button
            type="button"
            :disabled="isImporting"
            class="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 disabled:opacity-50"
            @click="submitImport"
          >
            {{ isImporting ? t('dataImport.importing') : t('dataImport.db.fetchImportBtn') }}
          </button>
        </div>
      </div>
    </template>

    <!-- Error -->
    <div v-if="errorMessage" class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
      {{ errorMessage }}
    </div>

    <!-- Result Summary -->
    <div
      v-if="result"
      class="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200"
    >
      <div class="flex items-center gap-2 font-semibold">
        <CheckCircleIcon class="h-4 w-4 text-emerald-600" />
        <span>
          {{ t('dataImport.successSummary', { created: result.created, updated: result.updated, skipped: result.skipped, type: result.data_type }) }}
        </span>
      </div>
      <div v-if="result.tables_imported?.length" class="mt-2 flex flex-wrap gap-1.5 text-[11px]">
        <span
          v-for="tbl in result.tables_imported"
          :key="tbl.table"
          class="rounded-md border border-emerald-200 bg-white/80 px-2 py-0.5 font-mono dark:border-emerald-800 dark:bg-neutral-900/70"
        >
          {{ tbl.table }} ({{ tbl.data_type }}): +{{ tbl.created }} / ~{{ tbl.updated }}
        </span>
      </div>
      <div
        v-if="result.llm_mapping"
        class="mt-2 rounded-lg border border-blue-200 bg-blue-50/80 p-2 text-[11px] text-blue-900 dark:border-blue-800 dark:bg-blue-950/50 dark:text-blue-200"
      >
        <div class="font-semibold">AI Column Mapping ({{ result.llm_mapping.model || 'LLM' }}):</div>
        <div class="mt-1 flex flex-wrap gap-1.5">
          <span
            v-for="(srcCol, targetField) in result.llm_mapping.mapping"
            :key="targetField"
            class="rounded bg-white/80 px-1.5 py-0.5 font-mono dark:bg-neutral-900/70"
          >
            {{ srcCol }} → {{ targetField }}
          </span>
        </div>
        <div v-if="result.llm_mapping.notes" class="mt-1 opacity-80">{{ result.llm_mapping.notes }}</div>
      </div>
      <div v-if="result.errors?.length" class="mt-2 rounded-lg border border-amber-200 bg-amber-50 p-2 text-[11px] text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
        <div class="font-semibold">Row notices ({{ result.errors.length }}):</div>
        <ul class="mt-0.5 list-disc pl-4">
          <li v-for="(err, idx) in result.errors.slice(0, 5)" :key="idx">{{ err }}</li>
        </ul>
      </div>
      <div v-if="result.preview.length" class="mt-2 overflow-x-auto">
        <table class="w-full border-collapse text-left text-[11px]">
          <thead>
            <tr class="border-b border-emerald-200 dark:border-emerald-800">
              <th v-for="col in Object.keys(result.preview[0])" :key="col" class="py-1 pr-3 font-semibold uppercase">
                {{ col }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, i) in result.preview" :key="i" class="border-b border-emerald-100/70 dark:border-emerald-900/40">
              <td v-for="col in Object.keys(result.preview[0])" :key="col" class="py-1 pr-3">
                {{ row[col] }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
