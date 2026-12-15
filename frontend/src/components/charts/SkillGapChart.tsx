import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";

interface SkillGapChartProps {
  missing: { skill: string; count: number }[];
  height?: number;
}

export function SkillGapChart({ missing, height = 240 }: SkillGapChartProps) {
  if (!missing.length) return null;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={missing.slice(0, 10)} margin={{ bottom: 40 }}>
        <XAxis
          dataKey="skill"
          angle={-35}
          textAnchor="end"
          height={70}
          tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
        />
        <YAxis tick={{ fontSize: 11 }} />
        <Tooltip
          contentStyle={{
            borderRadius: 8,
            background: "hsl(var(--card))",
            border: "1px solid hsl(var(--border))",
          }}
        />
        <Bar dataKey="count" radius={[6, 6, 0, 0]}>
          {missing.map((_, i) => (
            <Cell key={i} fill={i < 3 ? "#ef4444" : "#f97316"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
