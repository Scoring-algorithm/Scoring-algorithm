import axios from 'axios';
import type {
  AuditLogEntry,
  DashboardAnalytics,
  Thresholds,
  Transaction,
} from '../types/transaction';

// В dev-режиме Vite проксирует /api на backend, в Docker — Nginx.
const api = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
});

export const apiService = {
  /** Скачивает аудит-лог в CSV. Важно: запрос идёт через /api (как и остальные). */
  async downloadAuditCsv(eventType?: string, userId?: string): Promise<Blob> {
    const params = new URLSearchParams();
    if (eventType) params.append('event_type', eventType);
    if (userId) params.append('user_id', userId);

    const response = await api.get(`/audit/export-csv?${params.toString()}`, {
      responseType: 'blob',
    });
    return response.data;
  },

  /** Скачивает транзакции в CSV с учётом фильтров. */
  async downloadTransactionsCsv(userId?: string, decision?: string): Promise<Blob> {
    const params = new URLSearchParams();
    if (userId) params.append('user_id', userId);
    if (decision) params.append('decision', decision);

    const response = await api.get(`/transactions/export-csv?${params.toString()}`, {
      responseType: 'blob',
    });
    return response.data;
  },

  // Возвращаем объект с items и total
  getTransactions: async (params: {
    user_id?: string;
    decision?: string;
    skip?: number;
    limit?: number;
  }): Promise<{ items: Transaction[]; total: number }> => {
    const res = await api.get('/transactions', { params });
    return res.data;
  },

  scoreTransaction: async (data: {
    id: string;
    user_id: string;
    amount: number;
    device_id?: string;
    transaction_type?: string;
    merchant_category?: string;
    location?: string;
    scaled_time?: number;
    v_features?: Record<string, number>;
  }): Promise<Transaction> => {
    const res = await api.post('/score', data);
    return res.data;
  },

  getThresholds: async (): Promise<Thresholds> => {
    const res = await api.get('/thresholds');
    return res.data;
  },

  getDashboardAnalytics: async (): Promise<DashboardAnalytics> => {
    const res = await api.get('/analytics');
    return res.data;
  },

  getAuditLogs: async (params: {
    user_id?: string;
    event_type?: string;
    skip?: number;
    limit?: number;
  }): Promise<{ items: AuditLogEntry[]; total: number }> => {
    const res = await api.get('/audit', { params });
    return res.data;
  },

  updateThresholds: async (low_max: number, medium_max: number): Promise<Thresholds> => {
    const res = await api.post('/thresholds', { low_max, medium_max });
    return res.data;
  },
};
