"use client";

import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from "recharts";
import {
  CHART_PALETTE,
  chartTooltipStyle,
  chartLegendStyle,
} from "./chart-theme";
import { ChartReveal } from "@/components/ui/motion";

interface DonutChartProps {
  data: { name: string; value: number }[];
  height?: number;
}

export function DonutChart({ data, height = 220 }: DonutChartProps) {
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
            paddingAngle={3}
            dataKey="value"
            stroke="none"
            animationDuration={600}
            animationEasing="ease-out"
          >
            {data.map((_, i) => (
              <Cell key={i} fill={CHART_PALETTE[i % CHART_PALETTE.length]} />
            ))}
          </Pie>
          <Tooltip contentStyle={chartTooltipStyle} />
          <Legend wrapperStyle={chartLegendStyle} />
        </PieChart>
      </ResponsiveContainer>
    </ChartReveal>
  );
}
