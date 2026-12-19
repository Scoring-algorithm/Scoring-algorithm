// src/types/transaction.ts
export type Decision = 'approve' | 'review' | 'reject';
export type ReasonType = 'risk' | 'safe' | 'neutral';

export interface Feature {
  amount: number;
  amount_ratio: number;
  is_new_device: number;
  tx_count_history: number;
}

export interface Reason {
  type: ReasonType;
  text: string;
}

export interface Transaction {
  id: number;
  transaction_id: string;
  user_id: string;
  device_id: string | null;
  amount: number;
  currency: string;
  score: number;
  decision: Decision;
  threshold_low: number | null;
  threshold_medium: number | null;
  reasons?: Reason[];
  model_features?: Record<string, number>;
  created_at: string;
  features_used?: Feature;
  transaction_type?: string;
  merchant_category?: string;
  location?: string;
}

export interface Thresholds {
  id: number;
  low_max: number;
  medium_max: number;
}

// --- Аналитика дашборда ---

export interface AnalyticsSummary {
  approve: number;
  review: number;
  reject: number;
}

export interface TopRejection {
  reason: string;
  count: number;
}

export interface MonthlyTrend {
  month: string;
  approve: number;
  review: number;
  reject: number;
  avg_score: number;
}

export interface DailyTrend {
  day: string;
  approve: number;
  review: number;
  reject: number;
}

export interface ScoreDistributionBucket {
  range: string;
  count: number;
}

export interface RiskyUser {
  user_id: string;
  count: number;
}

/**
 * Ответ GET /analytics. При пустой БД backend возвращает {},
 * поэтому все поля опциональны.
 */
export interface DashboardAnalytics {
  summary?: AnalyticsSummary;
  total_amount?: number;
  top_rejections?: TopRejection[];
  overall_avg_score?: number;
  monthly_trends?: MonthlyTrend[];
  daily_trends?: DailyTrend[];
  score_distribution?: ScoreDistributionBucket[];
  top_risky_users?: RiskyUser[];
}

// --- Аудит-лог ---

export interface AuditPayload {
  transaction_id?: string;
  user_id?: string;
  score?: number;
  decision?: Decision;
  low?: number;
  medium?: number;
  [key: string]: unknown;
}

export interface AuditLogEntry {
  timestamp: string;
  event_type: string;
  actor: string;
  payload?: AuditPayload;
}
