import { useState } from "react";

const CATEGORIES = [
  "Housing",
  "Food",
  "Electronics",
  "Travel",
  "Utilities",
  "Shopping",
  "Entertainment",
  "Other",
];

function formatRs(value) {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  if (Number.isNaN(num)) return `Rs. ${value}`;
  return `Rs. ${num.toLocaleString("en-IN", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  })}`;
}

export default function Dashboard({
  month,
  onMonthChange,
  summary,
  todaySpend,
  onSavePlan,
  onSaveBudget,
}) {
  const [incomeInput, setIncomeInput] = useState("");
  const [goalInput, setGoalInput] = useState("");
  const [budgetCategory, setBudgetCategory] = useState("Food");
  const [budgetAmount, setBudgetAmount] = useState("");
  const [saving, setSaving] = useState(false);

  const budgets = summary?.budgets ?? [];
  const totalBudget = budgets.reduce((sum, b) => sum + Number(b.budget), 0);
  const warnings = budgets.filter((b) => b.warning);

  async function handlePlanSubmit(e) {
    e.preventDefault();
    const income = incomeInput !== "" ? incomeInput : summary?.income;
    const goal = goalInput !== "" ? goalInput : summary?.savings_goal;
    if (income === null || income === undefined || income === "") return;
    if (goal === null || goal === undefined || goal === "") return;

    setSaving(true);
    try {
      await onSavePlan({ income: Number(income), savings_goal: Number(goal) });
      setIncomeInput("");
      setGoalInput("");
    } finally {
      setSaving(false);
    }
  }

  async function handleBudgetSubmit(e) {
    e.preventDefault();
    if (!budgetAmount) return;
    setSaving(true);
    try {
      await onSaveBudget(budgetCategory, Number(budgetAmount));
      setBudgetAmount("");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="dashboard">
      <div className="topbar">
        <div>
          <h1>AI Budget Planner</h1>
          <p className="subtitle">Monthly spending, budgets &amp; savings</p>
        </div>

        <label className="month-picker">
          <span>Month</span>
          <input
            type="month"
            value={month}
            onChange={(e) => onMonthChange(e.target.value)}
          />
        </label>
      </div>

      <div className="plan-forms">
        <form className="inline-form" onSubmit={handlePlanSubmit}>
          <label>
            Income
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder={summary?.income ?? "150000"}
              value={incomeInput}
              onChange={(e) => setIncomeInput(e.target.value)}
            />
          </label>
          <label>
            Savings Goal
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder={summary?.savings_goal ?? "40000"}
              value={goalInput}
              onChange={(e) => setGoalInput(e.target.value)}
            />
          </label>
          <button type="submit" disabled={saving}>
            Save Plan
          </button>
        </form>

        <form className="inline-form" onSubmit={handleBudgetSubmit}>
          <label>
            Category
            <select
              value={budgetCategory}
              onChange={(e) => setBudgetCategory(e.target.value)}
            >
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </label>
          <label>
            Budget
            <input
              type="number"
              min="1"
              step="0.01"
              placeholder="6000"
              value={budgetAmount}
              onChange={(e) => setBudgetAmount(e.target.value)}
            />
          </label>
          <button type="submit" disabled={saving}>
            Set Budget
          </button>
        </form>
      </div>

      <div className="cards-grid">
        <div className="card">
          <span className="card-label">Today (IST)</span>
          <strong className="card-value">{formatRs(todaySpend)}</strong>
          <span className="card-sub">Current day spend</span>
        </div>

        <div className="card">
          <span className="card-label">Month Spend</span>
          <strong className="card-value">{formatRs(summary?.spent)}</strong>
          <span className="card-sub">
            {totalBudget > 0
              ? `of ${formatRs(totalBudget)} budgeted`
              : "No category budgets set"}
          </span>
        </div>

        <div className="card">
          <span className="card-label">Savings</span>
          <strong className="card-value">{formatRs(summary?.savings)}</strong>
          <span className="card-sub">
            {summary?.income != null ? (
              <>
                Goal {formatRs(summary.savings_goal)} ·{" "}
                <span className={summary.goal_met ? "badge ok" : "badge warn"}>
                  {summary.goal_met ? "Goal met" : "Below goal"}
                </span>
              </>
            ) : (
              "Set monthly income & goal"
            )}
          </span>
        </div>

        <div className="card">
          <span className="card-label">Top Day</span>
          <strong className="card-value">{formatRs(summary?.top_day_spent)}</strong>
          <span className="card-sub">{summary?.top_day ?? "No expenses yet"}</span>
        </div>
      </div>

      {warnings.length > 0 && (
        <div className="warnings-bar">
          {warnings.map((b) => (
            <span
              key={b.category}
              className={`warning-pill ${b.warning === "100%" ? "danger" : "caution"}`}
            >
              {b.category}: {b.percent}% of {formatRs(b.budget)} ({b.warning} alert)
            </span>
          ))}
        </div>
      )}

      {budgets.length > 0 && (
        <div className="budgets-list">
          {budgets.map((b) => {
            const pct = Math.min(Number(b.percent), 100);
            const barClass =
              b.warning === "100%"
                ? "fill danger"
                : b.warning === "80%"
                  ? "fill caution"
                  : "fill ok";
            return (
              <div key={b.category} className="budget-item">
                <div className="budget-row">
                  <span>{b.category}</span>
                  <span>
                    {formatRs(b.spent)} / {formatRs(b.budget)} ({b.percent}%)
                  </span>
                </div>
                <div className="progress-track">
                  <div className={barClass} style={{ width: `${pct}%` }} />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
