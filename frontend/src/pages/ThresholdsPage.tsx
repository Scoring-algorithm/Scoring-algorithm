import { useEffect, useState } from 'react';
import Button from '../components/Button';
import ErrorMessage from '../components/ErrorMessage';
import Loader from '../components/Loader';
import { apiService } from '../api/client';

export default function ThresholdsPage() {
  const [low, setLow] = useState(0.3);
  const [medium, setMedium] = useState(0.7);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    apiService
      .getThresholds()
      .then((data) => {
        if (cancelled) return;
        setLow(data.low_max);
        setMedium(data.medium_max);
      })
      .catch(() => {
        if (!cancelled) setLoadError(true);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const handleSave = async () => {
    // Дублируем проверку с backend, чтобы дать пользователю быстрый отклик.
    if (low < 0 || medium > 1 || low >= medium) {
      setError('Нижний порог должен быть меньше верхнего и в диапазоне 0..1.');
      return;
    }

    setSaving(true);
    setError(null);
    try {
      await apiService.updateThresholds(low, medium);
      alert('Пороги успешно обновлены! (Событие записано в аудит)');
    } catch {
      setError('Не удалось сохранить пороги. Проверьте значения и попробуйте снова.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Loader />;
  if (loadError) {
    return (
      <div style={{ maxWidth: 600 }}>
        <h1>Настройка порогов</h1>
        <ErrorMessage text="Не удалось загрузить пороги. Проверьте, запущен ли backend." />
      </div>
    );
  }

  return (
    <div style={{ maxWidth: 600 }}>
      <h1>Настройка порогов</h1>
      <div style={{ background: 'var(--color-surface)', padding: 32, borderRadius: 12, boxShadow: 'var(--shadow-md)' }}>
        {error && (
          <div style={{ marginBottom: 20 }}>
            <ErrorMessage text={error} />
          </div>
        )}

        <div style={{ marginBottom: 32 }}>
          <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 600 }}>
            <span>Одобрять, если Score меньше:</span>
            <span style={{ color: 'var(--color-success-text)' }}>{low}</span>
          </label>
          <input type="range" min="0" max="1" step="0.05" value={low} onChange={e => setLow(Number(e.target.value))} style={{ width: '100%', marginTop: 8 }} />
        </div>

        <div style={{ marginBottom: 32 }}>
          <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 600 }}>
            <span>Отклонять, если Score больше:</span>
            <span style={{ color: 'var(--color-danger-text)' }}>{medium}</span>
          </label>
          <input type="range" min="0" max="1" step="0.05" value={medium} onChange={e => setMedium(Number(e.target.value))} style={{ width: '100%', marginTop: 8 }} />
        </div>

        <div style={{ padding: 16, background: 'var(--color-surface-muted)', borderRadius: 8, marginBottom: 24 }}>
          <p style={{ margin: 0 }}>Зона проверки: от <b>{low}</b> до <b>{medium}</b></p>
        </div>

        <Button onClick={handleSave} disabled={saving}>
          {saving ? 'Сохранение...' : 'Сохранить настройки'}
        </Button>
      </div>
    </div>
  );
}
