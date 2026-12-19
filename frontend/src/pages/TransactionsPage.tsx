import { useCallback, useEffect, useState } from 'react';
import Badge from '../components/Badge';
import Button from '../components/Button';
import Loader from '../components/Loader';
import { apiService } from '../api/client';
import type { Transaction } from '../types/transaction';

// Вспомогательная функция для красивого вывода даты.
// Backend хранит время в UTC, но SQLite отдаёт его без суффикса зоны,
// поэтому явно дописываем "Z", чтобы браузер не считал его локальным.
const formatDate = (dateString: string) => {
  if (!dateString) return '-';
  const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/.test(dateString);
  const date = new Date(hasTimezone ? dateString : `${dateString}Z`);
  if (Number.isNaN(date.getTime())) return dateString;
  return date.toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  });
};

export default function TransactionsPage() {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<Transaction | null>(null);
  
  // Фильтры и пагинация
  const [filterUserId, setFilterUserId] = useState('');
  const [filterDecision, setFilterDecision] = useState('');
  const [page, setPage] = useState(0);
  const limit = 10;

  // Стейт для формы создания транзакции.
  // ID генерируется в обработчике открытия/отправки, а не во время render,
  // чтобы не нарушать правило чистоты React-компонентов.
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [formData, setFormData] = useState({
    id: '',
    user_id: 'user-1', 
    amount: 1000, 
    device_id: 'iphone-12',
    transaction_type: 'payment',
    merchant_category: 'retail',
    location: 'Moscow',
    scaled_time: 0,
    v1: 0, v2: 0, v3: 0, v4: 0, v5: 0
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiService.getTransactions({
        user_id: filterUserId || undefined,
        decision: filterDecision || undefined,
        skip: page * limit,
        limit: limit
      });
      setTransactions(data?.items || []);
      setTotal(data?.total || 0);
    } catch (e) {
      console.error(e);
      setTransactions([]);
    } finally {
      setLoading(false);
    }
  }, [filterUserId, filterDecision, page, limit]);

  const handleExportCSV = async () => {
    try {
      const blob = await apiService.downloadTransactionsCsv(
        filterUserId || undefined, 
        filterDecision || undefined
      );
      
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `transactions_${Date.now()}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch {
      alert("Не удалось выгрузить CSV-файл.");
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => { loadData(); }, 300);
    return () => clearTimeout(timer);
  }, [loadData]);

  const handleOpenForm = () => {
    setFormData((prev) => ({ ...prev, id: `TX-${Date.now()}` }));
    setIsFormOpen(true);
  };

  const handleScore = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiService.scoreTransaction({
        id: formData.id || `TX-${Date.now()}`,
        user_id: formData.user_id,
        amount: Number(formData.amount),
        device_id: formData.device_id,
        transaction_type: formData.transaction_type,
        merchant_category: formData.merchant_category,
        location: formData.location,
        // Передаем V-признаки как объект
        scaled_time: Number(formData.scaled_time),
        v_features: {
          "V1": Number(formData.v1),
          "V2": Number(formData.v2),
          "V3": Number(formData.v3),
          "V4": Number(formData.v4),
          "V5": Number(formData.v5),
        }
      });
      // Обновляем ID, чтобы следующая транзакция не получила дубликат
      setFormData({
        ...formData,
        id: `TX-${Date.now()}`,
        amount: 1000,
        v1: 0, v2: 0, v3: 0, v4: 0, v5: 0
      });
      if (page === 0) {
        loadData();
      } else {
        // Смена страницы сама вызовет loadData через useEffect
        setPage(0);
      }
    } catch {
      alert("Ошибка при отправке");
    }
  };

  const handleFilterChange = (setter: (value: string) => void, value: string) => {
    setter(value);
    setPage(0);
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 20 }}>
        <h1>Мониторинг транзакций</h1>
        <Button onClick={handleOpenForm}>+ Симулировать транзакцию</Button>
      </div>

{/* Панель фильтров */}
      <div style={{ display: 'flex', gap: '16px', marginBottom: '20px', background: 'var(--color-surface)', padding: '16px', borderRadius: '8px', boxShadow: 'var(--shadow-sm)', border: '1px solid var(--color-border)', alignItems: 'flex-end' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <span style={{ fontSize: '13px', fontWeight: 500, color: 'var(--color-text-muted)' }}>User ID</span>
          <input 
            type="text" 
            value={filterUserId} 
            onChange={(e) => handleFilterChange(setFilterUserId, e.target.value)} 
            placeholder="Поиск по юзеру..."
            style={{ padding: '6px 10px', borderRadius: '6px', border: '1px solid var(--color-input-border)', fontSize: '14px' }}
          />
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <span style={{ fontSize: '13px', fontWeight: 500, color: 'var(--color-text-muted)' }}>Решение</span>
          <select 
            value={filterDecision} 
            onChange={(e) => handleFilterChange(setFilterDecision, e.target.value)}
            style={{ padding: '6px 10px', borderRadius: '6px', border: '1px solid var(--color-input-border)', fontSize: '14px', background: 'var(--color-surface)', minWidth: '140px' }}
          >
            <option value="">Все решения</option>
            <option value="approve">approve</option>
            <option value="review">review</option>
            <option value="reject">reject</option>
          </select>
        </div>

        {/* Кнопка выгрузки */}
        <button 
          onClick={handleExportCSV}
          style={{
            padding: '8px 16px',
            background: 'var(--color-ink-button-bg)',
            color: 'var(--color-ink-button-text)',
            border: 'none',
            borderRadius: '6px',
            fontWeight: 500,
            fontSize: '14px',
            cursor: 'pointer',
            height: '35px',
            display: 'flex',
            alignItems: 'center',
            marginLeft: 'auto' // Прижимает кнопку к правому краю
          }}
        >
          Выгрузить CSV
        </button>
      </div>

      {loading ? <Loader /> : (
        <>
          <table style={{ width: '100%', background: 'var(--color-surface)', borderRadius: 8, borderCollapse: 'collapse', boxShadow: 'var(--shadow-md)' }}>
            <thead style={{ background: 'var(--color-surface-muted)', borderBottom: '1px solid var(--color-border)' }}>
              <tr>
                <th style={{ padding: 12, textAlign: 'left' }}>ID</th>
                {/* НОВАЯ КОЛОНКА */}
                <th style={{ padding: 12, textAlign: 'left' }}>Дата и время</th>
                <th style={{ padding: 12, textAlign: 'left' }}>Юзер</th>
                <th style={{ padding: 12, textAlign: 'left' }}>Сумма</th>
                <th style={{ padding: 12, textAlign: 'left' }}>Скоринг</th>
                <th style={{ padding: 12, textAlign: 'left' }}>Решение</th>
                <th style={{ padding: 12 }}></th>
              </tr>
            </thead>
            <tbody>
              {transactions && transactions.length > 0 ? (
                transactions.map((t) => (
                <tr key={t.id} style={{ borderBottom: '1px solid var(--color-border-subtle)', background: selected?.id === t.id ? 'var(--color-surface-muted)' : 'transparent' }}>
                  <td style={{ padding: 12, fontWeight: 500 }}>{t.transaction_id}</td>
                  {/* ВЫВОД ДАТЫ */}
                  <td style={{ padding: 12, color: 'var(--color-text-secondary)', fontSize: 14 }}>
                    {formatDate(t.created_at)}
                  </td>
                  <td style={{ padding: 12 }}>{t.user_id}</td>
                  <td style={{ padding: 12 }}>{t.amount.toLocaleString()} {t.currency}</td>
                  <td style={{ padding: 12 }}>
                    <span style={{ 
                      fontWeight: 700, 
                      color: 'var(--color-text)' // Если порогов нет (старые записи) — основной цвет текста
                    }}>
                      {t.score}
                    </span>
                  </td>
                  <td style={{ padding: 12 }}><Badge status={t.decision} /></td>
                  <td style={{ padding: 12, textAlign: 'right' }}>
                    <Button variant="secondary" onClick={() => setSelected(t)}>Детали</Button>
                  </td>
                </tr>
              ))
            ) : (
    <tr><td colSpan={7} style={{textAlign: 'center', padding: 20}}>Нет данных</td></tr>)}
            </tbody>
          </table>

          {/* ПАГИНАЦИЯ */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 16 }}>
            <span style={{ color: 'var(--color-text-muted)', fontSize: 14 }}>
              Найдено записей: {total}
            </span>
            <div style={{ display: 'flex', gap: 8 }}>
              <Button variant="secondary" onClick={() => setPage(p => Math.max(0, p - 1))} disabled={page === 0}>
                Назад
              </Button>
              <span style={{ padding: '8px 16px', fontSize: 14 }}>Стр. {page + 1}</span>
              <Button variant="secondary" onClick={() => setPage(p => p + 1)} disabled={(page + 1) * limit >= total}>
                Вперед
              </Button>
            </div>
          </div>
        </>
      )}

      {/* ================= МОДАЛЬНОЕ ОКНО ДЕТАЛЕЙ ================= */}
      {selected && (
        <div style={{ 
          position: 'fixed', inset: 0, background: 'var(--color-overlay)', 
          display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000,
          backdropFilter: 'blur(2px)'
        }}>
          <div style={{ 
            background: 'var(--color-surface)', padding: 32, borderRadius: 16, width: '100%', maxWidth: 500,
            boxShadow: 'var(--shadow-modal)'
          }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
              <h2 style={{ margin: 0, fontSize: 20 }}>Детали транзакции</h2>
              <Badge status={selected.decision} />
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 16, fontSize: 15 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--color-border-subtle)', paddingBottom: 8 }}>
                <span style={{ color: 'var(--color-text-muted)' }}>ID транзакции:</span>
                <span style={{ fontWeight: 600 }}>{selected.transaction_id}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--color-border-subtle)', paddingBottom: 8 }}>
                <span style={{ color: 'var(--color-text-muted)' }}>Дата и время:</span>
                <span style={{ fontWeight: 600 }}>{formatDate(selected.created_at)}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--color-border-subtle)', paddingBottom: 8 }}>
                <span style={{ color: 'var(--color-text-muted)' }}>Пользователь:</span>
                <span style={{ fontWeight: 600 }}>{selected.user_id}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--color-border-subtle)', paddingBottom: 8 }}>
                <span style={{ color: 'var(--color-text-muted)' }}>Устройство:</span>
                <span style={{ fontWeight: 600 }}>{selected.device_id || 'Неизвестно'}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--color-border-subtle)', paddingBottom: 8 }}>
                <span style={{ color: 'var(--color-text-muted)' }}>Сумма:</span>
                <span style={{ fontWeight: 600 }}>{selected.amount.toLocaleString()} {selected.currency}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--color-border-subtle)', paddingBottom: 8 }}>
                <span style={{ color: 'var(--color-text-muted)' }}>Скоринг (риск):</span>
                <span style={{ fontWeight: 700, color: selected.score >= (selected.threshold_medium ?? 0.7) ? 'var(--color-danger-text)' : selected.score >= (selected.threshold_low ?? 0.3) ? 'var(--color-warning-text)' : 'var(--color-success-text)' }}>
                  {selected.score}
                </span>
              </div>
            </div>

            {/* ПОРОГИ */}
            <div style={{ background: 'var(--color-surface-muted)', padding: 16, borderRadius: 8, marginTop: 8 }}>
              <div style={{ fontSize: 13, color: 'var(--color-text-muted)', marginBottom: 12, fontWeight: 600 }}>Пороги на момент решения:</div>
              
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13 }}>
                {/* Зона одобрения */}
                <div style={{ flex: selected.threshold_low ?? 0.3, height: 8, background: 'var(--color-success)', borderRadius: '4px 0 0 4px' }}></div>
                {/* Зона проверки */}
                <div style={{ flex: (selected.threshold_medium ?? 0.7) - (selected.threshold_low ?? 0.3), height: 8, background: 'var(--color-warning)' }}></div>
                {/* Зона отказа */}
                <div style={{ flex: 1 - (selected.threshold_medium ?? 0.7), height: 8, background: 'var(--color-danger)', borderRadius: '0 4px 4px 0' }}></div>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 8, fontSize: 12, color: 'var(--color-text-muted)' }}>
                <span>0.0</span>
                <span style={{ marginLeft: `${(selected.threshold_low ?? 0.3) * 100}%` }}>
                  Low: {selected.threshold_low ?? '—'}
                </span>
                <span style={{ marginLeft: `${((selected.threshold_medium ?? 0.7) - (selected.threshold_low ?? 0.3)) * 100}%` }}>
                  Med: {selected.threshold_medium ?? '—'}
                </span>
                <span>1.0</span>
              </div>
            </div>
            
              {/* БЛОК: ПРИЧИНЫ РЕШЕНИЯ */}
              {selected.reasons && selected.reasons.length > 0 && (
                <div style={{ marginTop: 16 }}>
                  <div style={{ fontSize: 13, color: 'var(--color-text-muted)', marginBottom: 12, fontWeight: 600 }}>
                    {selected.decision === 'approve' ? 'Факторы, учтенные при одобрении:' : 'Факторы, повлиявшие на решение:'}
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {selected.reasons.map((r, i) => (
                      <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 14 }}>
                        <span style={{ 
                          width: 10, height: 10, borderRadius: '50%', 
                          background: r.type === 'risk' ? 'var(--color-danger)' : r.type === 'safe' ? 'var(--color-success)' : 'var(--color-neutral)' 
                        }}></span>
                        <span style={{ 
                          color: r.type === 'risk' ? 'var(--color-error-text)' : r.type === 'safe' ? 'var(--color-success-text)' : 'var(--color-text-secondary)', 
                          fontWeight: 500 
                        }}>
                          {r.text}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

            <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 32 }}>
              <Button onClick={() => setSelected(null)}>Закрыть</Button>
            </div>
          </div>
        </div>
      )}

      {/* Модалка создания */}
      {isFormOpen && (
        <div style={{ position: 'fixed', inset: 0, background: 'var(--color-modal-overlay)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000 }}>
          <form onSubmit={handleScore} style={{ 
            background: 'var(--color-surface)', 
            padding: 24, 
            borderRadius: 12, 
            width: 500,             // Чуть шире (было 400)
            maxHeight: '90vh',      // Не выше 90% экрана
            overflowY: 'auto',      // Включаем скролл, если контент не влезает
            display: 'flex', 
            flexDirection: 'column'
            }}>
            <h2>Новая транзакция</h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginTop: 16 }}>
              <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                User ID 
                <input value={formData.user_id} onChange={e => setFormData({...formData, user_id: e.target.value})} style={{ padding: '6px 10px', borderRadius: '6px', border: '1px solid var(--color-input-border)' }} required />
              </label>
              <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                Amount
                <input type="number" value={formData.amount} onChange={e => setFormData({...formData, amount: Number(e.target.value)})} style={{ padding: '6px 10px', borderRadius: '6px', border: '1px solid var(--color-input-border)' }} required />
              </label>
              <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                Device ID
                <input value={formData.device_id} onChange={e => setFormData({...formData, device_id: e.target.value})} style={{ padding: '6px 10px', borderRadius: '6px', border: '1px solid var(--color-input-border)' }} />
              </label>
                            <details style={{ marginTop: 8, padding: 8, background: 'var(--color-surface-muted)', borderRadius: 8 }}>
                <summary style={{ fontSize: 13, color: 'var(--color-text-muted)', cursor: 'pointer', fontWeight: 600 }}>Параметры ML-модели (V1-V5)</summary>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginTop: 12 }}>
                  <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12 }}>
                    V1
                    <input type="number" step="any" value={formData.v1} onChange={e => setFormData({...formData, v1: Number(e.target.value)})} style={{ padding: '4px 8px', borderRadius: '4px', border: '1px solid var(--color-input-border)' }} />
                  </label>
                  <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12 }}>
                    V2
                    <input type="number" step="any" value={formData.v2} onChange={e => setFormData({...formData, v2: Number(e.target.value)})} style={{ padding: '4px 8px', borderRadius: '4px', border: '1px solid var(--color-input-border)' }} />
                  </label>
                  <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12 }}>
                    V3
                    <input type="number" step="any" value={formData.v3} onChange={e => setFormData({...formData, v3: Number(e.target.value)})} style={{ padding: '4px 8px', borderRadius: '4px', border: '1px solid var(--color-input-border)' }} />
                  </label>
                  <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12 }}>
                    V4
                    <input type="number" step="any" value={formData.v4} onChange={e => setFormData({...formData, v4: Number(e.target.value)})} style={{ padding: '4px 8px', borderRadius: '4px', border: '1px solid var(--color-input-border)' }} />
                  </label>
                  <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12 }}>
                    V5
                    <input type="number" step="any" value={formData.v5} onChange={e => setFormData({...formData, v5: Number(e.target.value)})} style={{ padding: '4px 8px', borderRadius: '4px', border: '1px solid var(--color-input-border)' }} />
                  </label>
                  <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 12 }}>
                    Scaled Time
                    <input type="number" step="any" value={formData.scaled_time} onChange={e => setFormData({...formData, scaled_time: Number(e.target.value)})} style={{ padding: '4px 8px', borderRadius: '4px', border: '1px solid var(--color-input-border)' }} />
                  </label>
                </div>
              </details>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 12, marginTop: 24 }}>
              <Button variant="secondary" onClick={() => setIsFormOpen(false)}>Отмена</Button>
              <button type="submit" style={{ padding: '8px 16px', background: 'var(--color-primary)', color: 'var(--color-primary-text)', border: 'none', borderRadius: '6px', fontWeight: 500, cursor: 'pointer' }}>
                Отправить
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}