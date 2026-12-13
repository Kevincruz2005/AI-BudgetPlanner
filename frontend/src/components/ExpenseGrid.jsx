import { useMemo, useRef, useState } from "react";
import { AllCommunityModule, ModuleRegistry, themeQuartz } from "ag-grid-community";
import { AgGridReact } from "ag-grid-react";

ModuleRegistry.registerModules([AllCommunityModule]);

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

function validateField(row, field) {
  if (!row) return null;
  if (field === "spent_on") {
    const val = String(row.spent_on ?? "").trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(val)) return "Date must be YYYY-MM-DD";
    const parsed = new Date(`${val}T00:00:00Z`);
    if (Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== val) {
      return "Enter a valid calendar date";
    }
  }
  if (field === "item") {
    const val = String(row.item ?? "").trim();
    if (val.length === 0) return "Item is required";
    if (val.length > 100) return "Item must be 100 chars or less";
  }
  if (field === "category") {
    const val = String(row.category ?? "").trim();
    if (val.length === 0) return "Category is required";
    if (val.length > 50) return "Category must be 50 chars or less";
  }
  if (field === "amount") {
    const raw = String(row.amount ?? "").trim();
    if (raw === "") return "Amount is required";
    const num = Number(raw);
    if (Number.isNaN(num) || num <= 0) return "Amount must be greater than 0";
    if (!/^\d+(\.\d{1,2})?$/.test(raw)) return "Max 2 decimal places";
  }
  return null;
}

function getRowErrors(row) {
  const errors = {};
  for (const field of ["spent_on", "item", "category", "amount"]) {
    const msg = validateField(row, field);
    if (msg) errors[field] = msg;
  }
  return errors;
}

export default function ExpenseGrid({
  month,
  expenses,
  defaultDate,
  onCreateExpense,
  onUpdateExpense,
  onDeleteExpenses,
}) {
  const gridRef = useRef(null);
  const [drafts, setDrafts] = useState([]);
  const [showAllMonths, setShowAllMonths] = useState(false);
  const [gridError, setGridError] = useState("");
  const [invalidMap, setInvalidMap] = useState({});

  const visibleSaved = useMemo(() => {
    if (showAllMonths) return expenses;
    return expenses.filter((e) => e.spent_on.startsWith(month));
  }, [expenses, month, showAllMonths]);

  const rowData = useMemo(() => [...drafts, ...visibleSaved], [drafts, visibleSaved]);

  function rowKey(data) {
    return data?._key ?? String(data?.id);
  }

  const columnDefs = useMemo(() => {
    const isInvalid = (params, field) =>
      Boolean(invalidMap[params.data?._key ?? String(params.data?.id)]?.[field]);

    return [
      {
        headerName: "Date",
        field: "spent_on",
        cellEditor: "agDateStringCellEditor",
        cellClassRules: { "cell-invalid": (p) => isInvalid(p, "spent_on") },
      },
      {
        headerName: "Item",
        field: "item",
        cellClassRules: { "cell-invalid": (p) => isInvalid(p, "item") },
      },
      {
        headerName: "Category",
        field: "category",
        cellEditor: "agSelectCellEditor",
        cellEditorParams: { values: CATEGORIES },
        cellClassRules: { "cell-invalid": (p) => isInvalid(p, "category") },
      },
      {
        headerName: "Amount (Rs.)",
        field: "amount",
        valueFormatter: (p) => (p.value === "" || p.value == null ? "" : `${p.value}`),
        cellClassRules: { "cell-invalid": (p) => isInvalid(p, "amount") },
      },
      {
        headerName: "Note",
        field: "note",
      },
    ];
  }, [invalidMap]);

  const defaultColDef = useMemo(
    () => ({
      editable: true,
      sortable: true,
      filter: true,
      resizable: true,
      flex: 1,
      minWidth: 120,
    }),
    [],
  );

  function handleAddRow() {
    setGridError("");
    const key = `draft-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    const newDraft = {
      _key: key,
      id: null,
      spent_on: defaultDate,
      item: "",
      category: "Food",
      amount: "",
      note: "",
    };
    setDrafts((prev) => [newDraft, ...prev]);
  }

  async function handleCellValueChanged(event) {
    const row = event.data;
    const key = rowKey(row);
    const isDraft = row.id == null;

    if (isDraft) {
      setDrafts((prev) => prev.map((d) => (d._key === key ? { ...row } : d)));
    }

    const errors = getRowErrors(row);
    if (Object.keys(errors).length > 0) {
      setInvalidMap((prev) => ({ ...prev, [key]: errors }));
      const changedField = event.colDef.field;
      if (errors[changedField]) {
        setGridError(errors[changedField]);
      } else if (!isDraft) {
        setGridError(Object.values(errors)[0]);
      }
      return;
    }

    const payload = {
      spent_on: String(row.spent_on).trim(),
      item: String(row.item).trim(),
      category: String(row.category).trim(),
      amount: String(row.amount).trim(),
      note: row.note ? String(row.note).trim() : null,
    };

    try {
      setGridError("");
      setInvalidMap((prev) => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
      if (isDraft) {
        await onCreateExpense(payload);
        setDrafts((prev) => prev.filter((d) => d._key !== key));
      } else {
        await onUpdateExpense(row.id, payload);
      }
    } catch (err) {
      const changedField = event.colDef.field;
      setInvalidMap((prev) => ({ ...prev, [key]: { [changedField]: err.message } }));
      setGridError(err.message);
    }
  }

  async function handleDeleteSelected() {
    const selected = gridRef.current?.api?.getSelectedRows() ?? [];
    if (selected.length === 0) {
      setGridError("Select one or more rows first to delete.");
      return;
    }

    const draftKeys = new Set(selected.filter((r) => r.id == null).map((r) => r._key));
    const savedIds = selected.filter((r) => r.id != null).map((r) => r.id);

    if (draftKeys.size > 0) {
      setDrafts((prev) => prev.filter((d) => !draftKeys.has(d._key)));
    }

    try {
      setGridError("");
      if (savedIds.length > 0) {
        await onDeleteExpenses(savedIds);
      }
    } catch (err) {
      setGridError(err.message);
    }
  }

  function handleExportCsv() {
    gridRef.current?.api?.exportDataAsCsv({
      fileName: `expenses-${showAllMonths ? "all" : month}.csv`,
    });
  }

  return (
    <section className="panel-card">
      <div className="grid-header">
        <div>
          <h3>Expenses</h3>
          <span className="subtitle">
            Click a cell to edit · Tab or Enter to move · Complete a new row to save
          </span>
        </div>

        <div className="grid-actions">
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={showAllMonths}
              onChange={(e) => setShowAllMonths(e.target.checked)}
            />
            Show all months
          </label>
          <button type="button" onClick={handleAddRow}>
            + Add row
          </button>
          <button type="button" className="btn-danger" onClick={handleDeleteSelected}>
            Delete
          </button>
          <button type="button" className="btn-secondary" onClick={handleExportCsv}>
            Export CSV
          </button>
        </div>
      </div>

      {gridError && <div className="error-banner grid-error">{gridError}</div>}

      <div className="ag-wrapper">
        <AgGridReact
          ref={gridRef}
          theme={themeQuartz}
          rowData={rowData}
          columnDefs={columnDefs}
          defaultColDef={defaultColDef}
          getRowId={(params) => rowKey(params.data)}
          rowSelection={{ mode: "multiRow" }}
          stopEditingWhenCellsLoseFocus={true}
          enterNavigatesVertically={true}
          enterNavigatesVerticallyAfterEdit={true}
          onCellValueChanged={handleCellValueChanged}
        />
      </div>
    </section>
  );
}
