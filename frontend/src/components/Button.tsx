import type { ReactNode } from 'react';

interface Props {
  children: ReactNode;
  onClick?: () => void;
  variant?: 'primary' | 'danger' | 'secondary';
  disabled?: boolean;
}

export default function Button({
  children,
  onClick,
  variant = 'primary',
  disabled,
}: Props) {
  const colors = {
    primary: 'var(--color-primary)',
    danger: 'var(--color-danger)',
    secondary: 'var(--color-text-muted)',
  };
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={{
        background: colors[variant],
        color: 'var(--color-primary-text)',
        border: 'none',
        padding: '8px 16px',
        borderRadius: 6,
        cursor: disabled ? 'not-allowed' : 'pointer',
        opacity: disabled ? 0.5 : 1,
        fontSize: 14,
      }}
    >
      {children}
    </button>
  );
}
