import { useData } from "./api";
import {
  AreaChart,
  Area,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  XAxis,
  YAxis,
  PieChart,
  Pie,
} from "recharts";
import {
  Clock3,
  ArrowUpRight,
  Activity,
  CircleCheck,
  TriangleAlert,
  ArrowRight,
} from "lucide-react";
import { Link } from "react-router-dom";
import { levels } from "./Investigation";
const colors = ["#e65464", "#f58a42", "#e8b242", "#5b82e9"];
type Count = { name: string; value: number };
type Stats = {
  total: number;
  open: number;
  completed: number;
  duration: number | null;
  severity: Count[];
  services: Count[];
  trend: { day: string; total: number }[];
  recent: {
    id: number;
    title: string;
    severity: string;
    service: string;
    status: string;
    created_at: string;
  }[];
};
export function Severity({ value }: { value: string }) {
  return (
    <span className={"severity " + value}>
      <i style={{ background: colors[levels.indexOf(value)] }} />
      {value}
    </span>
  );
}
export function Dashboard() {
  const { data: d, error } = useData<Stats>("/dashboard", 15000);
  if (error) return <p role="alert">{error.message}</p>;
  if (!d) return <div className="skeleton" />;
  const metrics = [
    {
      name: "Total incidents",
      value: d.total,
      Icon: Activity,
      color: "#6366e7",
    },
    {
      name: "Open incidents",
      value: d.open,
      Icon: TriangleAlert,
      color: "#dc842a",
    },
    {
      name: "Completed runs",
      value: d.completed,
      Icon: CircleCheck,
      color: "#119880",
    },
    {
      name: "Avg. investigation",
      value:
        d.duration === null
          ? "—"
          : d.duration < 1
            ? Math.round(d.duration * 1000) + " ms"
            : d.duration.toFixed(1) + " s",
      Icon: Clock3,
      color: "#5682d9",
    },
  ];
  const severity = levels.map((name, i) => ({
    name,
    fill: colors[i],
    value: d.severity.find((s) => s.name === name)?.value || 0,
  }));
  return (
    <div className="stack">
      <div className="metrics">
        {metrics.map(({ name, value, Icon, color }) => (
          <section key={name} className="card">
            <div className="row">
              <span
                className="metric-icon"
                style={{ color, background: color + "14" }}
              >
                <Icon size={17} />
              </span>
              {name}
            </div>
            <strong>{value}</strong>
          </section>
        ))}
      </div>
      {!d.total && (
        <div className="card row between wrap">
          <h2>Start with a sample or your own incident</h2>
          <Link className="btn" to="/new">
            New investigation <ArrowRight size={16} />
          </Link>
        </div>
      )}
      <div className="charts">
        <section className="card stack">
          <div className="row between">
            <h2>Incident trend</h2>
            <small>Last 14 days</small>
          </div>
          <div style={{ height: 210 }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={d.trend}
                margin={{ top: 8, right: 14, bottom: 0, left: -25 }}
              >
                <defs>
                  <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0" stopColor="#6868ec" stopOpacity={0.23} />
                    <stop offset="1" stopColor="#6868ec" stopOpacity={0.01} />
                  </linearGradient>
                </defs>
                <CartesianGrid
                  vertical={false}
                  stroke="var(--line)"
                  strokeDasharray="4 4"
                />
                <XAxis
                  dataKey="day"
                  tickLine={false}
                  axisLine={false}
                  fontSize={11}
                  minTickGap={24}
                  tickMargin={10}
                />
                <YAxis
                  allowDecimals={false}
                  tickLine={false}
                  axisLine={false}
                  fontSize={11}
                />
                <Tooltip
                  contentStyle={{
                    background: "var(--card)",
                    borderColor: "var(--line)",
                    borderRadius: 8,
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="total"
                  name="Incidents"
                  stroke="#6265eb"
                  strokeWidth={2.5}
                  fill="url(#area)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="card stack">
          <h2>Severity breakdown</h2>
          <div className="row pie">
            <div className="donut">
              <PieChart width={154} height={154}>
                <Pie
                  data={
                    d.total ? severity : [{ value: 1, fill: "var(--line)" }]
                  }
                  dataKey="value"
                  innerRadius={54}
                  outerRadius={71}
                  paddingAngle={2}
                  stroke="none"
                  isAnimationActive={false}
                />
              </PieChart>
              <strong>
                {d.total}
                <small>Incidents</small>
              </strong>
            </div>
            <div className="stack grow">
              {severity.map((s) => (
                <div className="row between" key={s.name}>
                  <Severity value={s.name} />
                  <b>{s.value}</b>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>
      <div className="charts">
        <section className="card stack">
          <div className="row between">
            <h2>Recent investigations</h2>
            <Link className="row link" to="/history">
              View all <ArrowRight size={14} />
            </Link>
          </div>
          {d.recent.length === 0 && (
            <p>Saved investigations will appear here.</p>
          )}
          {d.recent.map((r) => (
            <Link to={"/runs/" + r.id} className="recent row" key={r.id}>
              <span className={"dot " + r.status} />
              <div className="grow">
                <strong>{r.title}</strong>
                <p>
                  {r.service} · {new Date(r.created_at).toLocaleDateString()}
                </p>
              </div>
              <Severity value={r.severity} />
              <ArrowUpRight size={16} />
            </Link>
          ))}
        </section>
        <section className="card stack">
          <h2>Most affected services</h2>
          {d.services.length === 0 && <p>No incident data yet.</p>}
          {d.services.map((s) => (
            <div key={s.name}>
              <div className="row between">
                <span>{s.name}</span>
                <b>{s.value}</b>
              </div>
              <div className="meter">
                <div
                  style={{ width: (100 * s.value) / d.services[0].value + "%" }}
                />
              </div>
            </div>
          ))}
        </section>
      </div>
    </div>
  );
}
