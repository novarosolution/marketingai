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
  chartTooltipStyle,
  chartLegendStyle,
  chartAxisTick,
} from "./chart-theme";
import { ChartReveal } from "@/components/ui/motion";
import { formatShortDate } from "@/lib/format";

export interface LineSeries {
  key: string;
  name: string;
  color: string;
  data: { date: string; value: number }[];
}

interface LineChartProps {
  series: LineSeries[];
  height?: number;
  valueFormatter?: (v: number) => string;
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
}: LineChartProps) {
  const data = mergeSeries(series);

  return (
    <ChartReveal>
      <ResponsiveContainer width="100%" height={height}>
        <RechartsLine data={data} margin={chartMargin}>
          <CartesianGrid
            stroke={CHART_HEX.grid}
            strokeDasharray="3 3"
            vertical={false}
          />
          <XAxis
            dataKey="date"
            tick={chartAxisTick}
            tickFormatter={formatShortDate}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tick={chartAxisTick}
            axisLine={false}
            tickLine={false}
            tickFormatter={valueFormatter}
            width={56}
          />
          <Tooltip
            contentStyle={chartTooltipStyle}
            labelFormatter={(label) =>
              typeof label === "string" ? formatShortDate(label) : String(label ?? "")
            }
            formatter={(value) =>
              value !== undefined ? valueFormatter(Number(value)) : ""
            }
          />
          <Legend wrapperStyle={chartLegendStyle} />
          {series.map((s) => (
            <Line
              key={s.key}
              type="monotone"
              dataKey={s.key}
              name={s.name}
              stroke={s.color}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, fill: s.color, strokeWidth: 0 }}
              animationDuration={600}
              animationEasing="ease-out"
            />
          ))}
        </RechartsLine>
      </ResponsiveContainer>
    </ChartReveal>
  );
}
