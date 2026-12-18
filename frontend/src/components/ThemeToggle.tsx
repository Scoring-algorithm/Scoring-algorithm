import { useTheme } from '../theme/theme';

export default function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === 'dark';
  const label = isDark ? 'Включить светлую тему' : 'Включить тёмную тему';

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={label}
      title={label}
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 8,
        width: '100%',
        marginTop: 24,
        padding: '8px 12px',
        borderRadius: 6,
        border: '1px solid var(--color-sidebar-border)',
        background: 'transparent',
        color: 'var(--color-sidebar-text)',
        cursor: 'pointer',
        fontSize: 14,
        textAlign: 'left',
      }}
    >
      <span aria-hidden="true">{isDark ? '☀️' : '🌙'}</span>
      <span>{isDark ? 'Светлая тема' : 'Тёмная тема'}</span>
    </button>
  );
}
