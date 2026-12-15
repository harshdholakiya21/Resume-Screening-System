import {
  Radar,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

interface SkillRadarChartProps {
  data: { skill: string; value: number }[];
  height?: number;
}

/** Radar chart for multi-dimensional candidate fit (score breakdown). */
export function SkillRadarChart({ data, height = 260 }: SkillRadarChartProps) {
  if (!data.length) {
    return (
      <p className="flex h-[200px] items-center justify-center text-sm text-muted-foreground">
        No score dimensions
      </p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <RadarChart data={data} cx="50%" cy="50%" outerRadius="75%">
        <PolarGrid className="stroke-border" />
        <PolarAngleAxis dataKey="skill" tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }} />
        <Radar
          name="Score"
          dataKey="value"
          stroke="hsl(243 75% 59%)"
          fill="hsl(243 75% 59%)"
          fillOpacity={0.35}
        />
        <Tooltip
          contentStyle={{
            borderRadius: 8,
            border: "1px solid hsl(var(--border))",
            background: "hsl(var(--card))",
          }}
        />
      </RadarChart>
    </ResponsiveContainer>
  );
}
