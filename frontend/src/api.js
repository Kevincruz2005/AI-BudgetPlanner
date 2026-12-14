const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function formatErrorDetail(detail, status) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((err) => {
        const field = Array.isArray(err.loc) ? err.loc[err.loc.length - 1] : "field";
        return `${field}: ${err.msg}`;
      })
      .join(", ");
  }
  return `Request failed (${status})`;
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });

  if (res.status === 204) return null;

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(formatErrorDetail(data?.detail, res.status));
  }
  return data;
}

export const api = {
  listExpenses: () => request("/expenses"),
  createExpense: (payload) =>
    request("/expenses", { method: "POST", body: JSON.stringify(payload) }),
  updateExpense: (id, payload) =>
    request(`/expenses/${id}`, { method: "PUT", body: JSON.stringify(payload) }),
  deleteExpense: (id) => request(`/expenses/${id}`, { method: "DELETE" }),
  getSummary: (month) => request(`/months/${month}/summary`),
  setMonthPlan: (month, payload) =>
    request(`/months/${month}`, { method: "PUT", body: JSON.stringify(payload) }),
  setBudget: (month, category, amount) =>
    request(`/months/${month}/budgets/${encodeURIComponent(category)}`, {
      method: "PUT",
      body: JSON.stringify({ amount }),
    }),
  sendChat: (message, sessionId, confirm = null) =>
    request("/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        session_id: sessionId,
        ...(confirm !== null ? { confirm } : {}),
      }),
    }),
};
