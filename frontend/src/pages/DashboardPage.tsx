// src/pages/DashboardPage.tsx
import { useEffect, useState, useRef } from 'react';
import {
  BarChart, Bar, LineChart, Line, PieChart, Pie, Cell, 
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer
} from 'recharts';
import html2canvas from 'html2canvas';
import { jsPDF } from 'jspdf';
import { apiService } from '../api/client';
import Loader from '../components/Loader';

export default function DashboardPage() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [isExporting, setIsExporting] = useState(false);
  const dashboardRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    apiService.getDashboardAnalytics()
      .then(res => { setData(res); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  const handleDownloadPdf = async () => {
    if (!dashboardRef.current) return;
    setIsExporting(true);
    try {
      const canvas = await html2canvas(dashboardRef.current, { scale: 2, backgroundColor: '#f1f5f9', useCORS: true });
      const imgData = canvas.toDataURL('image/png');
      const pdf = new jsPDF('landscape', 'mm', 'a4');
      const pdfWidth = pdf.internal.pageSize.getWidth();
      const pdfHeight = pdf.internal.pageSize.getHeight();
      const ratio = Math.min(pdfWidth / canvas.width, pdfHeight / canvas.height);
      pdf.addImage(imgData, 'PNG', (pdfWidth - canvas.width * ratio) / 2, (pdfHeight - canvas.height * ratio) / 2, canvas.width * ratio, canvas.height * ratio);
      pdf.save(`dashboard_report_${Date.now()}.pdf`);
    } catch (error) {
      alert("Не удалось скачать PDF.");
    } finally {
      setIsExporting(false);
    }
  };

  if (loading) return <Loader />;
  if (!data || !data.summary) return <div>Нет данных для отображения</div>;

  const { summary, total_amount, top_rejections, monthly_trends, daily_trends, score_distribution, top_risky_users, overall_avg_score } = data;
  
  const total = summary.approve + summary.review + summary.reject;
  const fraudPercent = ((summary.reject / total) * 100).toFixed(1);
  
  const pieData = [
    { name: 'Одобрено', value: summary.approve, color: '#16a34a' },
    { name: 'На проверке', value: summary.review, color: '#f59e0b' },
    { name: 'Отклонено', value: summary.reject, color: '#dc2626' },
  ].filter(d => d.value > 0);

  const cardStyle = { background: '#fff', padding: 20, borderRadius: 12, boxShadow: '0 1px 3px rgba(0,0,0,0.1)', display: 'flex', flexDirection: 'column' as const };
  const titleStyle = { margin: '0 0 16px 0', fontSize: 15, fontWeight: 600, color: '#1e293b' };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
        <h1 style={{ margin: 0 }}>Аналитический дашборд</h1>
        <button onClick={handleDownloadPdf} disabled={isExporting} style={{ background: '#2563eb', color: '#fff', border: 'none', padding: '10px 20px', borderRadius: '8px', fontWeight: 600, cursor: isExporting ? 'wait' : 'pointer' }}>
          {isExporting ? 'Генерация...' : '📥 Скачать PDF'}
        </button>
      </div>

      <div ref={dashboardRef} style={{ padding: '10px', background: '#f1f5f9' }}>
        
{/* НОВЫЙ РЯД: KPI-КАРТОЧКИ */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16, marginBottom: 24 }}>
          
          {/* 1. Всего транзакций */}
          <div style={cardStyle}>
            <div style={{ fontSize: 13, color: '#64748b', fontWeight: 600, marginBottom: 8 }}>ВСЕГО ТРАНЗАКЦИЙ</div>
            <div style={{ fontSize: 28, fontWeight: 700, color: '#0f172a' }}>{total.toLocaleString()}</div>
          </div>

          {/* 2. Доля отклонений */}
          <div style={cardStyle}>
            <div style={{ fontSize: 13, color: '#64748b', fontWeight: 600, marginBottom: 8 }}>ДОЛЯ ОТКЛОНЕНИЙ</div>
            <div style={{ fontSize: 28, fontWeight: 700, color: '#dc2626' }}>{fraudPercent}%</div>
          </div>

          {/* 3. Средний скор */}
          <div style={cardStyle}>
            <div style={{ fontSize: 13, color: '#64748b', fontWeight: 600, marginBottom: 8 }}>СРЕДНИЙ СКОР</div>
            <div style={{ fontSize: 28, fontWeight: 700, color: '#2563eb' }}>
              {overall_avg_score.toFixed(2)} {/* <--- Теперь тут точное число */}
            </div>
          </div>
          
        </div>ы

        {/* РЯД 2: Пирог и Распределение скоринга */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <div style={cardStyle}>
            <h3 style={titleStyle}>Соотношение решений</h3>
            <div style={{ height: 250 }}>
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie 
                    data={pieData} 
                    dataKey="value" 
                    nameKey="name" 
                    cx="50%" 
                    cy="50%" 
                    innerRadius={60} 
                    outerRadius={90} 
                    paddingAngle={2}
                    // Добавляем подписи с процентами прямо на сегментах
                    label={({ percent }) => `${(percent * 100).toFixed(1)}%`}
                    labelLine={false}
                  >
                    {pieData.map((entry, index) => <Cell key={`cell-${index}`} fill={entry.color} />)}
                  </Pie>
                  
                  {/* Обновляем тултип, чтобы при наведении показывал и штуки, и проценты */}
                  <Tooltip 
                    formatter={(value: number, name: string, props: any) => [
                      `${value} шт. (${(props.payload.value / total * 100).toFixed(1)}%)`, 
                      name
                    ]} 
                  />
                  
                  {/* Обновляем легенду, добавляя проценты */}
                  <Legend 
                    verticalAlign="middle" 
                    align="right" 
                    layout="vertical"
                    formatter={(value, entry: any) => {
                      return `${value}`;
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div style={cardStyle}>
            <h3 style={titleStyle}>Распределение скоринга (Гистограмма)</h3>
            <div style={{ height: 250 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={score_distribution} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="range" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(value: number) => [value, 'Кол-во транзакций']} />
                  <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* РЯД 3: Тренды по месяцам */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <div style={cardStyle}>
            <h3 style={titleStyle}>Решения по месяцам</h3>
            <div style={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthly_trends} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="approve" name="Одобрено" fill="#16a34a" stackId="a" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="review" name="На проверке" fill="#f59e0b" stackId="a" />
                  <Bar dataKey="reject" name="Отклонено" fill="#dc2626" stackId="a" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div style={cardStyle}>
            <h3 style={titleStyle}>Средний скоринг по месяцам</h3>
            <div style={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={monthly_trends} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                  <YAxis domain={[0, 1]} tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(value: number) => [value, 'Средний скор']} />
                  <Line type="monotone" dataKey="avg_score" stroke="#3b82f6" strokeWidth={3} dot={{ r: 4 }} activeDot={{ r: 6 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* РЯД 4: Дни недели, Топ причин и Рисковые юзеры */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 24 }}>
          <div style={cardStyle}>
            <h3 style={titleStyle}>По дням недели</h3>
            <div style={{ height: 250 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={daily_trends} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="day" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="approve" name="Одобрено" fill="#16a34a" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="reject" name="Отклонено" fill="#dc2626" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div style={cardStyle}>
            <h3 style={titleStyle}>Топ-5 причин отказа</h3>
            <div style={{ height: 250 }}>
              {top_rejections.length === 0 ? <div style={{color: '#64748b', textAlign: 'center', paddingTop: 80}}>Нет данных</div> : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={top_rejections} layout="vertical" margin={{ top: 0, right: 20, left: 10, bottom: 0 }}>
                    <XAxis type="number" tick={{ fontSize: 12 }} />
                    <YAxis dataKey="reason" type="category" width={120} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#dc2626" radius={[0, 4, 4, 0]} barSize={20} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div style={cardStyle}>
            <h3 style={titleStyle}>Топ рисковых пользователей</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginTop: 10 }}>
              {top_risky_users.length === 0 ? <div style={{color: '#64748b'}}>Нет отклонений</div> : 
                top_risky_users.map((u: any, i: number) => (
                  <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 12px', background: '#f8fafc', borderRadius: 8, borderLeft: '3px solid #dc2626' }}>
                    <span style={{ fontWeight: 500, fontSize: 14 }}>{u.user_id}</span>
                    <span style={{ background: '#fee2e2', color: '#991b1b', padding: '2px 8px', borderRadius: 12, fontSize: 12, fontWeight: 600 }}>
                      {u.count} отказов
                    </span>
                  </div>
                ))
              }
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}