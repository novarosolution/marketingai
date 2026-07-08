"use client";

import {
  BarChart as RechartsBar,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import {
  CHART_HEX,
  CHART_COLORS,
  getChartPalette,
  chartMargin,
  getChartAxisTick,
} from "./chart-theme";
import { RichChartTooltip } from "./chart-tooltip";
import { ChartReveal } from "@/components/ui/motion";
import { formatCompactNumber } from "@/lib/format";
import { useReducedMotion } from "@/hooks/use-reduced-motion";

interface BarChartProps {
  data: { label: string; value: number }[];
  color?: string;
  height?: number;
  valueFormatter?: (v: number) => string;
  multiColor?: boolean;
}

export function BarChart({
  data,
  color = CHART_HEX.royal,
  height = 240,
  valueFormatter = (v) => v.toLocaleString("en-IN"),
  multiColor = true,
}: BarChartProps) {
  const reducedMotion = useReducedMotion();
  const palette = getChartPalette();
  const axisTick = getChartAxisTick();

  return (
    <ChartReveal>
      <ResponsiveContainer width="100%" height={height}>
        <RechartsBar data={data} margin={chartMargin}>
          <CartesianGrid
            stroke={CHART_HEX.grid}
            strokeDasharray="2 6"
            vertical={false}
          />
          <XAxis
            dataKey="label"
            tick={axisTick}
            axisLine={false}
            tickLine={false}
            interval={0}
            angle={data.length > 5 ? -24 : 0}
            textAnchor={data.length > 5 ? "end" : "middle"}
            height={data.length > 5 ? 48 : 30}
          />
          <YAxis
            tick={axisTick}
            axisLine={false}
            tickLine={false}
            tickFormatter={formatCompactNumber}
            width={48}
          />
          <Tooltip
            cursor={{ fill: CHART_COLORS.cursor }}
            content={<RichChartTooltip valueFormatter={valueFormatter} />}
            wrapperStyle={{ outline: "none", zIndex: 20 }}
          />
          <Bar
            dataKey="value"
            radius={[6, 6, 0, 0]}
            maxBarSize={52}
            animationDuration={reducedMotion ? 0 : 450}
            animationEasing="ease-out"
          >
            {data.map((_, i) => (
              <Cell
                key={i}
                fill={multiColor ? palette[i % palette.length] : color}
              />
            ))}
          </Bar>
        </RechartsBar>
      </ResponsiveContainer>
    </ChartReveal>
  );
}
