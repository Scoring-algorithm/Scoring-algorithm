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
import { useTheme } from '../theme/theme';

const chartPalettes = {
  light: {
    bg: '#f1f5f9',
    text: '#0f172a',
    muted: '#64748b',
    grid: '#e2e8f0',
    axis: '#64748b',
    accent: '#3b82f6',
    success: '#16a34a',
    warning: '#f59e0b',
    danger: '#dc2626',
    tooltipBg: '#ffffff',
    tooltipBorder: '#e2e8f0',
    cursor: 'rgba(100, 116, 139, 0.12)',
    cursorLine: '#64748b',
  },
  dark: {
    bg: '#0f172a',
    text: '#f1f5f9',
    muted: '#94a3b8',
    grid: '#334155',
    axis: '#94a3b8',
    accent: '#60a5fa',
    success: '#16a34a',
    warning: '#f59e0b',
    danger: '#dc2626',
    tooltipBg: '#1e293b',
    tooltipBorder: '#334155',
    cursor: 'rgba(148, 163, 184, 0.15)',
    cursorLine: '#94a3b8',
  },
};

interface PieLabelProps {
  cx?: number;
  cy?: number;
  midAngle?: number;
  outerRadius?: number;
  percent?: number;
}

export default function DashboardPage() {
  const { theme } = useTheme();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [isExporting, setIsExporting] = useState(false);
  const dashboardRef = useRef<HTMLDivElement>(null);
  const chartColors = chartPalettes[theme];

  useEffect(() => {
    apiService.getDashboardAnalytics()
      .then(res => { setData(res); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  const handleDownloadPdf = async () => {
    if (!dashboardRef.current) return;
    setIsExporting(true);
    try {
      const canvas = await html2canvas(dashboardRef.current, { scale: 2, backgroundColor: chartColors.bg, useCORS: true });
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

  const { summary, top_rejections, monthly_trends, daily_trends, score_distribution, top_risky_users, overall_avg_score } = data;

  const total = summary.approve + summary.review + summary.reject;
  const fraudPercent = ((summary.reject / total) * 100).toFixed(1);

  const pieData = [
    { name: 'Одобрено', value: summary.approve, color: chartColors.success },
    { name: 'На проверке', value: summary.review, color: chartColors.warning },
    { name: 'Отклонено', value: summary.reject, color: chartColors.danger },
  ].filter(d => d.value > 0);

  const tooltipStyles = {
    contentStyle: {
      backgroundColor: chartColors.tooltipBg,
      border: `1px solid ${chartColors.tooltipBorder}`,
      borderRadius: 8,
      color: chartColors.text,
      boxShadow: 'var(--shadow-md)',
    },
    labelStyle: { color: chartColors.muted },
    itemStyle: { color: chartColors.text },
  };

  const barTooltipCursor = { fill: chartColors.cursor };
  const lineTooltipCursor = { stroke: chartColors.cursorLine, strokeWidth: 1 };

  const renderPieLabel = ({ cx = 0, cy = 0, midAngle = 0, outerRadius = 0, percent = 0 }: PieLabelProps) => {
    const radius = outerRadius + 18;
    const x = cx + radius * Math.cos(-midAngle * (Math.PI / 180));
    const y = cy + radius * Math.sin(-midAngle * (Math.PI / 180));
    return (
      <text
        x={x}
        y={y}
        fill={chartColors.axis}
        textAnchor={x > cx ? 'start' : 'end'}
        dominantBaseline="central"
        fontSize={12}
      >
        {`${(percent * 100).toFixed(1)}%`}
      </text>
    );
  };

  const cardStyle = { background: 'var(--color-surface)', padding: 20, borderRadius: 12, boxShadow: 'var(--shadow-md)', display: 'flex', flexDirection: 'column' as const };
  const titleStyle = { margin: '0 0 16px 0', fontSize: 15, fontWeight: 600, color: 'var(--color-text)' };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
        <h1 style={{ margin: 0 }}>Аналитический дашборд</h1>
        <button onClick={handleDownloadPdf} disabled={isExporting} style={{ background: 'var(--color-primary)', color: 'var(--color-primary-text)', border: 'none', padding: '10px 20px', borderRadius: '8px', fontWeight: 600, cursor: isExporting ? 'wait' : 'pointer' }}>
          {isExporting ? 'Генерация...' : '📥 Скачать PDF'}
        </button>
      </div>

      <div ref={dashboardRef} style={{ padding: '10px', background: 'var(--color-bg)' }}>
        
{/* НОВЫЙ РЯД: KPI-КАРТОЧКИ */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16, marginBottom: 24 }}>
          
          {/* 1. Всего транзакций */}
          <div style={cardStyle}>
            <div style={{ fontSize: 13, color: 'var(--color-text-muted)', fontWeight: 600, marginBottom: 8 }}>ВСЕГО ТРАНЗАКЦИЙ</div>
            <div style={{ fontSize: 28, fontWeight: 700, color: 'var(--color-text)' }}>{total.toLocaleString()}</div>
          </div>

          {/* 2. Доля отклонений */}
          <div style={cardStyle}>
            <div style={{ fontSize: 13, color: 'var(--color-text-muted)', fontWeight: 600, marginBottom: 8 }}>ДОЛЯ ОТКЛОНЕНИЙ</div>
            <div style={{ fontSize: 28, fontWeight: 700, color: 'var(--color-danger-text)' }}>{fraudPercent}%</div>
          </div>

          {/* 3. Средний скор */}
          <div style={cardStyle}>
            <div style={{ fontSize: 13, color: 'var(--color-text-muted)', fontWeight: 600, marginBottom: 8 }}>СРЕДНИЙ СКОР</div>
            <div style={{ fontSize: 28, fontWeight: 700, color: 'var(--color-primary)' }}>
              {overall_avg_score.toFixed(2)} {/* <--- Теперь тут точное число */}
            </div>
          </div>
          
        </div>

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
                    label={renderPieLabel}
                    labelLine={false}
                  >
                    {pieData.map((entry, index) => <Cell key={`cell-${index}`} fill={entry.color} />)}
                  </Pie>
                  
                  {/* Обновляем тултип, чтобы при наведении показывал и штуки, и проценты */}
                  <Tooltip {...tooltipStyles} formatter={(value: any, name: any, props: any) => [
                    `${value} шт. (${((props.payload.value / total) * 100).toFixed(1)}%)`, 
                    name
                  ]} />
                  
                  {/* Обновляем легенду, добавляя проценты */}
                  <Legend 
                    verticalAlign="middle" 
                    align="right" 
                    layout="vertical"
                    formatter={(value) => {
                      return <span style={{ color: chartColors.muted }}>{value}</span>;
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
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={chartColors.grid} />
                  <XAxis dataKey="range" tick={{ fontSize: 12, fill: chartColors.axis }} />
                  <YAxis tick={{ fontSize: 12, fill: chartColors.axis }} />
                  <Tooltip {...tooltipStyles} cursor={barTooltipCursor} formatter={(value: any) => [value, 'Кол-во транзакций']} />
                  <Bar dataKey="count" fill={chartColors.accent} radius={[4, 4, 0, 0]} />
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
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={chartColors.grid} />
                  <XAxis dataKey="month" tick={{ fontSize: 12, fill: chartColors.axis }} />
                  <YAxis tick={{ fontSize: 12, fill: chartColors.axis }} />
                  <Tooltip {...tooltipStyles} cursor={barTooltipCursor} />
                  <Legend />
                  <Bar dataKey="approve" name="Одобрено" fill={chartColors.success} stackId="a" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="review" name="На проверке" fill={chartColors.warning} stackId="a" />
                  <Bar dataKey="reject" name="Отклонено" fill={chartColors.danger} stackId="a" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div style={cardStyle}>
            <h3 style={titleStyle}>Средний скоринг по месяцам</h3>
            <div style={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={monthly_trends} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={chartColors.grid} />
                  <XAxis dataKey="month" tick={{ fontSize: 12, fill: chartColors.axis }} />
                  <YAxis domain={[0, 1]} tick={{ fontSize: 12, fill: chartColors.axis }} />
                  <Tooltip {...tooltipStyles} cursor={lineTooltipCursor} formatter={(value: any) => [value, 'Средний скор']} />
                  <Line
                    type="monotone"
                    dataKey="avg_score"
                    stroke={chartColors.accent}
                    strokeWidth={3}
                    dot={{ r: 4, fill: chartColors.tooltipBg, stroke: chartColors.accent, strokeWidth: 2 }}
                    activeDot={{ r: 6, fill: chartColors.accent, stroke: chartColors.tooltipBg }}
                  />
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
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={chartColors.grid} />
                  <XAxis dataKey="day" tick={{ fontSize: 12, fill: chartColors.axis }} />
                  <YAxis tick={{ fontSize: 12, fill: chartColors.axis }} />
                  <Tooltip {...tooltipStyles} cursor={barTooltipCursor} />
                  <Bar dataKey="approve" name="Одобрено" fill={chartColors.success} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="reject" name="Отклонено" fill={chartColors.danger} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div style={cardStyle}>
            <h3 style={titleStyle}>Топ-5 причин отказа</h3>
            <div style={{ height: 250 }}>
              {top_rejections.length === 0 ? <div style={{color: 'var(--color-text-muted)', textAlign: 'center', paddingTop: 80}}>Нет данных</div> : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={top_rejections} layout="vertical" margin={{ top: 0, right: 20, left: 10, bottom: 0 }}>
                    <XAxis type="number" tick={{ fontSize: 12, fill: chartColors.axis }} />
                    <YAxis dataKey="reason" type="category" width={120} tick={{ fontSize: 11, fill: chartColors.axis }} />
                    <Tooltip {...tooltipStyles} cursor={barTooltipCursor} />
                    <Bar dataKey="count" fill={chartColors.danger} radius={[0, 4, 4, 0]} barSize={20} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div style={cardStyle}>
            <h3 style={titleStyle}>Топ рисковых пользователей</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginTop: 10 }}>
              {top_risky_users.length === 0 ? <div style={{color: 'var(--color-text-muted)'}}>Нет отклонений</div> : 
                top_risky_users.map((u: any, i: number) => (
                  <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 12px', background: 'var(--color-surface-muted)', borderRadius: 8, borderLeft: '3px solid var(--color-danger)' }}>
                    <span style={{ fontWeight: 500, fontSize: 14 }}>{u.user_id}</span>
                    <span style={{ background: 'var(--color-error-bg)', color: 'var(--color-error-text)', padding: '2px 8px', borderRadius: 12, fontSize: 12, fontWeight: 600 }}>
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
