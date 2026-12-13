import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const COLORS = ["#2563eb", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6"];

function formatCurrency(val) {
  return `Rs. ${Number(val).toLocaleString("en-IN")}`;
}

export default function Charts({ summary }) {
  const dailyData = Object.entries(summary?.by_day ?? {}).map(([day, amount]) => ({
    day: day.slice(5),
    amount: Number(amount),
  }));

  const categoryData = Object.entries(summary?.by_category ?? {}).map(
    ([category, amount]) => ({
      name: category,
      value: Number(amount),
    }),
  );

  return (
    <section className="charts-grid">
      <div className="panel-card">
        <h3>Daily Spend</h3>
        {dailyData.length === 0 ? (
          <p className="empty-note">No expenses recorded for this month.</p>
        ) : (
          <div className="chart-box">
            <ResponsiveContainer width="100%" height={230}>
              <BarChart data={dailyData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day" fontSize={12} />
                <YAxis fontSize={12} />
                <Tooltip formatter={(val) => formatCurrency(val)} />
                <Bar dataKey="amount" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      <div className="panel-card">
        <h3>By Category</h3>
        {categoryData.length === 0 ? (
          <p className="empty-note">No category spending for this month.</p>
        ) : (
          <div className="chart-box">
            <ResponsiveContainer width="100%" height={230}>
              <PieChart>
                <Pie
                  data={categoryData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  outerRadius={78}
                  innerRadius={40}
                >
                  {categoryData.map((entry, idx) => (
                    <Cell key={entry.name} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(val) => formatCurrency(val)} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </section>
  );
}
