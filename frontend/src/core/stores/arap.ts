import { defineStore } from 'pinia'
import { ref } from 'vue'

import { apiClient } from '@/shared/api/client'
import { useEntityStore } from '@/shared/stores/entity'

export interface Party {
  id: number
  entity: number
  name: string
  party_type: 'customer' | 'vendor' | 'both'
  tax_id: string
  email: string
  phone: string
  payment_terms_days: number
  is_active: boolean
}

export interface DocumentLineInput {
  description: string
  quantity: string
  unit_price: string
}

export interface DocumentLine extends DocumentLineInput {
  id: number
  amount: string
}

export type DocumentStatus = 'draft' | 'sent' | 'partially_paid' | 'paid' | 'cancelled'

export interface FinancialDocument {
  id: number
  party: number
  party_name: string
  issue_date: string
  due_date: string
  currency: string
  status: DocumentStatus
  memo: string
  lines: DocumentLine[]
  total: string
  amount_paid: string
  balance_due: string
  is_overdue: boolean
  // REQ-BI-004 -- Bill-only (Invoice's serializer doesn't set this field),
  // shared here rather than a separate Bill type since FinancialDocument
  // already covers both and this is the one field that doesn't apply to both.
  anomaly_warning?: string | null
  created_at: string
}

export interface AgingRow {
  document_id: number
  party_name: string
  due_date: string
  balance_due: string
  days_overdue: number
  bucket: string
}

// AR/AP state (REQ-CORE-AR-*/AP-*). Core, not a package -- lives under
// src/core/ alongside the GL/COA store (technical.md §10.1).
//
// REQ-CORE-ENT-001: scoped to useEntityStore().currentEntityId, same as
// ledger.ts -- Invoice/Bill have no entity field of their own (derived from
// party.entity, per apps/core/views.py), so their fetches filter by
// `?entity=` (which the backend translates to `party__entity`) even though
// the field on the record itself is `party`, not `entity`.
export const useARAPStore = defineStore('arap', () => {
  const parties = ref<Party[]>([])
  const invoices = ref<FinancialDocument[]>([])
  const bills = ref<FinancialDocument[]>([])
  const arAging = ref<AgingRow[]>([])
  const apAging = ref<AgingRow[]>([])

  async function fetchParties() {
    const entity = useEntityStore().currentEntityId
    const { data } = await apiClient.get('core/parties/', { params: { page_size: 200, entity } })
    parties.value = data.results ?? data
  }

  async function createParty(payload: Partial<Party>) {
    const entity = useEntityStore().currentEntityId
    const { data } = await apiClient.post<Party>('core/parties/', { ...payload, entity })
    parties.value.unshift(data)
    return data
  }

  async function updateParty(id: number, payload: Partial<Party>) {
    const { data } = await apiClient.patch<Party>(`core/parties/${id}/`, payload)
    const idx = parties.value.findIndex((p) => p.id === id)
    if (idx !== -1) parties.value[idx] = data
    return data
  }

  async function fetchInvoices() {
    const entity = useEntityStore().currentEntityId
    const { data } = await apiClient.get('core/invoices/', { params: { page_size: 50, entity } })
    invoices.value = data.results ?? data
  }

  async function createInvoice(
    party: number,
    issue_date: string,
    due_date: string,
    memo: string,
    lines: DocumentLineInput[],
  ) {
    const { data } = await apiClient.post<FinancialDocument>('core/invoices/', {
      party,
      issue_date,
      due_date,
      memo,
      lines,
    })
    invoices.value.unshift(data)
    return data
  }

  async function sendInvoice(id: number) {
    const { data } = await apiClient.post<FinancialDocument>(`core/invoices/${id}/send_document/`)
    const idx = invoices.value.findIndex((d) => d.id === id)
    if (idx !== -1) invoices.value[idx] = data
    return data
  }

  async function updateInvoice(id: number, payload: { due_date?: string; memo?: string }) {
    const { data } = await apiClient.patch<FinancialDocument>(`core/invoices/${id}/`, payload)
    const idx = invoices.value.findIndex((d) => d.id === id)
    if (idx !== -1) invoices.value[idx] = data
    return data
  }

  async function payInvoice(id: number, amount: string, date: string) {
    await apiClient.post('core/payments/', { invoice: id, amount, date })
    const { data } = await apiClient.get<FinancialDocument>(`core/invoices/${id}/`)
    const idx = invoices.value.findIndex((d) => d.id === id)
    if (idx !== -1) invoices.value[idx] = data
    return data
  }

  async function fetchBills() {
    const entity = useEntityStore().currentEntityId
    const { data } = await apiClient.get('core/bills/', { params: { page_size: 50, entity } })
    bills.value = data.results ?? data
  }

  async function createBill(
    party: number,
    issue_date: string,
    due_date: string,
    memo: string,
    lines: DocumentLineInput[],
  ) {
    const { data } = await apiClient.post<FinancialDocument>('core/bills/', {
      party,
      issue_date,
      due_date,
      memo,
      lines,
    })
    bills.value.unshift(data)
    return data
  }

  async function sendBill(id: number) {
    const { data } = await apiClient.post<FinancialDocument>(`core/bills/${id}/send_document/`)
    const idx = bills.value.findIndex((d) => d.id === id)
    if (idx !== -1) bills.value[idx] = data
    return data
  }

  async function updateBill(id: number, payload: { due_date?: string; memo?: string }) {
    const { data } = await apiClient.patch<FinancialDocument>(`core/bills/${id}/`, payload)
    const idx = bills.value.findIndex((d) => d.id === id)
    if (idx !== -1) bills.value[idx] = data
    return data
  }

  async function payBill(id: number, amount: string, date: string) {
    await apiClient.post('core/payments/', { bill: id, amount, date })
    const { data } = await apiClient.get<FinancialDocument>(`core/bills/${id}/`)
    const idx = bills.value.findIndex((d) => d.id === id)
    if (idx !== -1) bills.value[idx] = data
    return data
  }

  async function fetchARAging() {
    const entity = useEntityStore().currentEntityId
    const { data } = await apiClient.get<AgingRow[]>('core/reports/ar-aging/', { params: { entity } })
    arAging.value = data
  }

  async function fetchAPAging() {
    const entity = useEntityStore().currentEntityId
    const { data } = await apiClient.get<AgingRow[]>('core/reports/ap-aging/', { params: { entity } })
    apAging.value = data
  }

  return {
    parties,
    invoices,
    bills,
    arAging,
    apAging,
    fetchParties,
    createParty,
    updateParty,
    fetchInvoices,
    createInvoice,
    sendInvoice,
    updateInvoice,
    payInvoice,
    fetchBills,
    createBill,
    sendBill,
    updateBill,
    payBill,
    fetchARAging,
    fetchAPAging,
  }
})
