"use client";

import {
  BarChart as RechartsBar,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import {
  CHART_HEX,
  chartMargin,
  chartTooltipStyle,
  chartAxisTick,
} from "./chart-theme";
import { ChartReveal } from "@/components/ui/motion";

interface BarChartProps {
  data: { label: string; value: number }[];
  color?: string;
  height?: number;
  valueFormatter?: (v: number) => string;
}

export function BarChart({
  data,
  color = CHART_HEX.royal,
  height = 240,
  valueFormatter = (v) => v.toLocaleString("en-IN"),
}: BarChartProps) {
  return (
    <ChartReveal>
      <ResponsiveContainer width="100%" height={height}>
        <RechartsBar data={data} margin={chartMargin}>
          <CartesianGrid
            stroke={CHART_HEX.grid}
            strokeDasharray="3 3"
            vertical={false}
          />
          <XAxis
            dataKey="label"
            tick={chartAxisTick}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tick={chartAxisTick}
            axisLine={false}
            tickLine={false}
            tickFormatter={valueFormatter}
            width={48}
          />
          <Tooltip
            contentStyle={chartTooltipStyle}
            formatter={(value) =>
              value !== undefined ? valueFormatter(Number(value)) : ""
            }
          />
          <Bar
            dataKey="value"
            fill={color}
            radius={[6, 6, 0, 0]}
            maxBarSize={48}
            animationDuration={600}
            animationEasing="ease-out"
          />
        </RechartsBar>
      </ResponsiveContainer>
    </ChartReveal>
  );
}
