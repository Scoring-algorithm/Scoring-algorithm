import { Link, Outlet, useLocation } from 'react-router-dom';
import ThemeToggle from './ThemeToggle';

export default function Layout() {
  const location = useLocation();
  const links = [
    { to: '/transactions', label: 'Транзакции' },
    { to: '/thresholds', label: 'Пороги' },
    { to: '/dashboard', label: 'Дашборд' },
    { to: '/audit', label: 'Аудит-лог' },
  ];

  return (
    <div style={{ display: 'flex', minHeight: '100vh', fontFamily: 'Arial, sans-serif' }}>
      <aside
        style={{
          width: 220,
          background: 'var(--color-sidebar-bg)',
          color: 'var(--color-sidebar-text)',
          padding: 20,
        }}
      >
        <h3 style={{ marginTop: 0 }}>Scoring System</h3>
        <nav style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 24 }}>
          {links.map((l) => (
            <Link
              key={l.to}
              to={l.to}
              style={{
                color: 'var(--color-sidebar-text)',
                textDecoration: 'none',
                padding: '8px 12px',
                borderRadius: 6,
                background:
                  location.pathname === l.to ? 'var(--color-sidebar-active)' : 'transparent',
              }}
            >
              {l.label}
            </Link>
          ))}
        </nav>
        <ThemeToggle />
      </aside>
      <main
        style={{
          flex: 1,
          padding: 24,
          background: 'var(--color-bg)',
          color: 'var(--color-text)',
        }}
      >
        <Outlet />
      </main>
    </div>
  );
}
