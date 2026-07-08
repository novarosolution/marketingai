"use client";

import {
  LineChart as RechartsLine,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import {
  CHART_HEX,
  chartMargin,
  getChartLegendStyle,
  getChartAxisTick,
} from "./chart-theme";
import { RichChartTooltip } from "./chart-tooltip";
import { ChartReveal } from "@/components/ui/motion";
import { formatShortDate, formatCompactNumber } from "@/lib/format";
import { useReducedMotion } from "@/hooks/use-reduced-motion";

export interface LineSeries {
  key: string;
  name: string;
  color: string;
  data: { date: string; value: number }[];
  dashed?: boolean;
}

interface LineChartProps {
  series: LineSeries[];
  height?: number;
  valueFormatter?: (v: number) => string;
  showLegend?: boolean;
  compactAxis?: boolean;
}

function mergeSeries(series: LineSeries[]) {
  const map = new Map<string, Record<string, number | string>>();
  for (const s of series) {
    for (const point of s.data) {
      const row = map.get(point.date) ?? { date: point.date };
      row[s.key] = point.value;
      map.set(point.date, row);
    }
  }
  return Array.from(map.values()).sort((a, b) =>
    String(a.date).localeCompare(String(b.date))
  );
}

export function LineChart({
  series,
  height = 280,
  valueFormatter = (v) => v.toLocaleString("en-IN"),
  showLegend,
  compactAxis = true,
}: LineChartProps) {
  const reducedMotion = useReducedMotion();
  const data = mergeSeries(series);
  const legend = showLegend ?? series.length > 1;
  const axisTick = getChartAxisTick();
  const legendStyle = getChartLegendStyle();
  const axisFormatter = compactAxis
    ? (v: number) => formatCompactNumber(v)
    : valueFormatter;

  return (
    <ChartReveal>
      <ResponsiveContainer width="100%" height={height}>
        <RechartsLine data={data} margin={chartMargin}>
          <CartesianGrid
            stroke={CHART_HEX.grid}
            strokeDasharray="2 6"
            vertical={false}
          />
          <XAxis
            dataKey="date"
            tick={axisTick}
            tickFormatter={formatShortDate}
            axisLine={false}
            tickLine={false}
            minTickGap={24}
          />
          <YAxis
            tick={axisTick}
            axisLine={false}
            tickLine={false}
            tickFormatter={axisFormatter}
            width={52}
          />
          <Tooltip
            cursor={{ stroke: CHART_HEX.grid, strokeWidth: 1 }}
            content={
              <RichChartTooltip valueFormatter={valueFormatter} />
            }
            wrapperStyle={{ outline: "none", zIndex: 20 }}
          />
          {legend && <Legend wrapperStyle={legendStyle} />}
          {series.map((s) => (
            <Line
              key={s.key}
              type="monotone"
              dataKey={s.key}
              name={s.name}
              stroke={s.color}
              strokeWidth={s.dashed ? 1.5 : 2}
              strokeDasharray={s.dashed ? "4 4" : undefined}
              dot={false}
              activeDot={{ r: 5, fill: s.color, strokeWidth: 0 }}
              animationDuration={reducedMotion ? 0 : 450}
              animationEasing="ease-out"
            />
          ))}
        </RechartsLine>
      </ResponsiveContainer>
    </ChartReveal>
  );
}
