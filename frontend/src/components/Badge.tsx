// src/components/Badge.tsx
import type { Decision } from '../types/transaction';

const colors: Record<Decision, string> = {
  approve: 'var(--color-success)',
  reject: 'var(--color-danger)',
  review: 'var(--color-warning)',
};

const labels: Record<Decision, string> = {
  approve: 'Одобрено',
  reject: 'Отклонено',
  review: 'На проверке',
};

export default function Badge({ status }: { status: Decision }) {
  return (
    <span
      style={{
        background: colors[status],
        color: '#fff',
        padding: '4px 12px',
        borderRadius: 16,
        fontSize: 12,
        fontWeight: 600,
      }}
    >
      {labels[status]}
    </span>
  );
}
