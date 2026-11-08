import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export const CHART_COLORS = ['#12908b', '#d9a02f', '#6366f1', '#e11d48', '#16a34a', '#0ea5e9'];

export interface Series {
  key: string;
  label: string;
  color?: string;
}

type Row = Record<string, string | number>;
type Formatter = (value: number) => string;

interface ChartProps {
  data: Row[];
  xKey: string;
  series: Series[];
  title: string;
  height?: number;
  yFormat?: Formatter;
  xFormat?: (value: string) => string;
}

const AXIS = { fontSize: 12 };
const TIP = {
  contentStyle: {
    background: 'var(--surface)',
    border: '1px solid var(--border)',
    borderRadius: 11,
    boxShadow: '0 12px 30px -10px rgb(0 0 0 / 30%)',
    color: 'var(--text)',
  },
  cursor: { stroke: 'var(--border-strong)', fill: 'var(--surface-3)', fillOpacity: 0.5 },
};

export function LineChartCard({
  data,
  xKey,
  series,
  title,
  height = 260,
  yFormat,
  xFormat,
}: ChartProps) {
  return (
    <figure className="chart" aria-label={title}>
      <figcaption>{title}</figcaption>
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid strokeDasharray="4 4" vertical={false} />
          <XAxis dataKey={xKey} tick={AXIS} tickFormatter={xFormat} minTickGap={24} />
          <YAxis tick={AXIS} tickFormatter={yFormat} width={72} />
          <Tooltip
            {...TIP}
            labelFormatter={(l) => (xFormat ? xFormat(String(l)) : String(l))}
            formatter={(v) => (yFormat && typeof v === 'number' ? yFormat(v) : String(v))}
          />
          {series.length > 1 && <Legend />}
          {series.map((s, i) => (
            <Line
              key={s.key}
              type="monotone"
              dataKey={s.key}
              name={s.label}
              stroke={s.color ?? CHART_COLORS[i % CHART_COLORS.length]}
              strokeWidth={3}
              dot={data.length <= 31 ? { r: 3 } : false}
              activeDot={{ r: 6 }}
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </figure>
  );
}

export function BarChartCard({
  data,
  xKey,
  series,
  title,
  height = 260,
  yFormat,
  xFormat,
  horizontal = false,
}: ChartProps & { horizontal?: boolean }) {
  return (
    <figure className="chart" aria-label={title}>
      <figcaption>{title}</figcaption>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart
          data={data}
          layout={horizontal ? 'vertical' : 'horizontal'}
          margin={{ top: 8, right: 16, bottom: 0, left: horizontal ? 56 : 8 }}
        >
          <CartesianGrid strokeDasharray="4 4" vertical={false} />
          {horizontal ? (
            <>
              <XAxis type="number" tick={AXIS} tickFormatter={yFormat} />
              <YAxis type="category" dataKey={xKey} tick={AXIS} width={140} />
            </>
          ) : (
            <>
              <XAxis dataKey={xKey} tick={AXIS} tickFormatter={xFormat} />
              <YAxis tick={AXIS} tickFormatter={yFormat} width={72} />
            </>
          )}
          <Tooltip
            {...TIP}
            formatter={(v) => (yFormat && typeof v === 'number' ? yFormat(v) : String(v))}
          />
          {series.length > 1 && <Legend />}
          {series.map((s, i) => (
            <Bar
              key={s.key}
              dataKey={s.key}
              name={s.label}
              fill={s.color ?? CHART_COLORS[i % CHART_COLORS.length]}
              radius={[6, 6, 0, 0]}
              isAnimationActive={false}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </figure>
  );
}
