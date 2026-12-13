import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import Charts from "./components/Charts";
import ChatPanel from "./components/ChatPanel";
import Dashboard from "./components/Dashboard";
import ExpenseGrid from "./components/ExpenseGrid";
import "./App.css";

function getIstToday() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

export default function App() {
  const [month, setMonth] = useState("2026-11");
  const [summary, setSummary] = useState(null);
  const [expenses, setExpenses] = useState([]);
  const [error, setError] = useState("");
  const [aiOpen, setAiOpen] = useState(false);
  const [sessionId] = useState(() => crypto.randomUUID());

  const loadData = useCallback(async (targetMonth) => {
    try {
      setError("");
      const [summaryData, expenseList] = await Promise.all([
        api.getSummary(targetMonth),
        api.listExpenses(),
      ]);
      setSummary(summaryData);
      setExpenses(expenseList);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([api.getSummary(month), api.listExpenses()])
      .then(([summaryData, expenseList]) => {
        if (!active) return;
        setError("");
        setSummary(summaryData);
        setExpenses(expenseList);
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [month]);

  const istToday = getIstToday();
  const todaySpend = expenses
    .filter((e) => e.spent_on === istToday)
    .reduce((sum, e) => sum + Number(e.amount), 0);

  async function handleSavePlan(payload) {
    try {
      setError("");
      await api.setMonthPlan(month, payload);
      await loadData(month);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSaveBudget(category, amount) {
    try {
      setError("");
      await api.setBudget(month, category, amount);
      await loadData(month);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreateExpense(payload) {
    await api.createExpense(payload);
    await loadData(month);
  }

  async function handleUpdateExpense(id, payload) {
    await api.updateExpense(id, payload);
    await loadData(month);
  }

  async function handleDeleteExpenses(ids) {
    await Promise.all(ids.map((id) => api.deleteExpense(id)));
    await loadData(month);
  }

  const defaultRowDate = istToday.startsWith(month) ? istToday : `${month}-01`;

  return (
    <div className="app-shell">
      <main className="main-pane">
        {error && <div className="error-banner">{error}</div>}

        <Dashboard
          month={month}
          onMonthChange={setMonth}
          summary={summary}
          todaySpend={todaySpend}
          onSavePlan={handleSavePlan}
          onSaveBudget={handleSaveBudget}
        />

        <Charts summary={summary} />

        <ExpenseGrid
          month={month}
          expenses={expenses}
          defaultDate={defaultRowDate}
          onCreateExpense={handleCreateExpense}
          onUpdateExpense={handleUpdateExpense}
          onDeleteExpenses={handleDeleteExpenses}
        />
      </main>

      {aiOpen && (
        <ChatPanel sessionId={sessionId} onAfterChat={() => loadData(month)} />
      )}

      <button
        type="button"
        className="ai-toggle"
        onClick={() => setAiOpen((prev) => !prev)}
      >
        {aiOpen ? "Close AI" : "Open AI"}
      </button>
    </div>
  );
}
