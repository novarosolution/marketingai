"use client";

import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from "recharts";
import {
  CHART_PALETTE,
  chartLegendStyle,
} from "./chart-theme";
import { RichChartTooltip } from "./chart-tooltip";
import { ChartReveal } from "@/components/ui/motion";
import { formatCompactNumber } from "@/lib/format";
import { useReducedMotion } from "@/hooks/use-reduced-motion";

interface DonutChartProps {
  data: { name: string; value: number }[];
  height?: number;
  valueFormatter?: (v: number) => string;
  showLegend?: boolean;
}

export function DonutChart({
  data,
  height = 220,
  valueFormatter = formatCompactNumber,
  showLegend = true,
}: DonutChartProps) {
  const reducedMotion = useReducedMotion();
  const total = data.reduce((sum, d) => sum + d.value, 0);

  return (
    <ChartReveal>
      <ResponsiveContainer width="100%" height={height}>
        <PieChart>
          <Pie
            data={data}
            cx="50%"
            cy="50%"
            innerRadius="58%"
            outerRadius="78%"
            paddingAngle={2}
            dataKey="value"
            stroke="none"
            animationDuration={reducedMotion ? 0 : 450}
            animationEasing="ease-out"
          >
            {data.map((_, i) => (
              <Cell key={i} fill={CHART_PALETTE[i % CHART_PALETTE.length]} />
            ))}
          </Pie>
          <Tooltip
            content={
              <RichChartTooltip
                valueFormatter={(v) => {
                  const pct = total ? ((v / total) * 100).toFixed(1) : "0";
                  return `${valueFormatter(v)} (${pct}%)`;
                }}
                labelFormatter={(name) => name}
              />
            }
            wrapperStyle={{ outline: "none", zIndex: 20 }}
          />
          {showLegend && data.length > 1 && (
            <Legend wrapperStyle={chartLegendStyle} />
          )}
        </PieChart>
      </ResponsiveContainer>
    </ChartReveal>
  );
}
