import React, { useState, useRef, useEffect } from "react";
import { FileSpreadsheet, X, ArrowRight } from "lucide-react";
import "./review.css";

export default function Review({ statement, close, save, money, busy, error }) {
  const { rows, file } = statement;
  const ready = rows.filter((r) => r.status === "Ready").map((r) => r.index);
  const [chosen, setChosen] = useState(new Set(ready));
  const [filter, setFilter] = useState("All");
  const dialog = useRef(null);
  useEffect(() => {
    dialog.current.showModal();
  }, []);
  const shown = rows.filter(
    (r) =>
      filter === "All" ||
      (filter === "Skipped" ? r.status !== "Ready" : r.status === "Ready"),
  );
  const totals = rows.reduce(
    (v, r) =>
      chosen.has(r.index) && r.type === "debit" ? v + r.amount_paise : v,
    0,
  );
  return (
    <dialog
      ref={dialog}
      className="reviewBox"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <div className="reviewTitle">
        <div className="fileMark">
          <FileSpreadsheet />
        </div>
        <div>
          <h2>Review statement</h2>
          <p>
            {file.name} · {rows.length} rows detected
          </p>
        </div>
        <button
          disabled={busy}
          className="icon-btn"
          aria-label="Close preview"
          onClick={close}
        >
          <X size={19} />
        </button>
      </div>
      <div className="reviewOptions">
        <div className="switch">
          {["All", "Ready", "Skipped"].map((f, i) => (
            <button
              key={f}
              aria-pressed={filter === f}
              onClick={() => setFilter(f)}
            >
              {f} {[rows.length, ready.length, rows.length - ready.length][i]}
            </button>
          ))}
        </div>
        <span>Check dates, amounts and IDs before saving.</span>
      </div>
      <div className="reviewRows">
        <table>
          <thead>
            <tr>
              <th>
                <input
                  aria-label="Select all ready rows"
                  type="checkbox"
                  checked={!!ready.length && chosen.size === ready.length}
                  disabled={!ready.length || busy}
                  onChange={(e) =>
                    setChosen(new Set(e.target.checked ? ready : []))
                  }
                />
              </th>
              <th>Date</th>
              <th>Merchant / ID</th>
              <th>Type</th>
              <th className="numeric">Amount</th>
              <th>Decision</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((r) => (
              <tr key={r.index}>
                <td>
                  <input
                    type="checkbox"
                    aria-label={"Include row " + r.line}
                    disabled={busy || r.status !== "Ready"}
                    checked={chosen.has(r.index)}
                    onChange={(e) => {
                      const next = new Set(chosen);
                      if (e.target.checked) next.add(r.index);
                      else next.delete(r.index);
                      setChosen(next);
                    }}
                  />
                </td>
                <td className="nowrap">{r.date || "Row " + r.line}</td>
                <td>
                  <strong>{r.merchant || "—"}</strong>
                  <small>
                    {r.id}
                    {r.original_id ? " → " + r.original_id : ""}
                  </small>
                </td>
                <td>{r.type || "—"}</td>
                <td className="numeric amount">
                  {r.amount_paise != null ? money(r.amount_paise) : "—"}
                </td>
                <td>
                  <span
                    className={
                      "status " + (r.status === "Ready" ? "recorded" : "review")
                    }
                  >
                    {r.status}
                  </span>
                  <small>
                    {r.reason || r.category}
                    {r.source ? " · " + r.source : ""}
                  </small>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!shown.length && <p className="empty">No rows in this view.</p>}
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="reviewFoot">
        <div>
          <strong>{money(totals)}</strong>
          <small>Selected debits · refunds checked on import</small>
        </div>
        <button className="button secondary" disabled={busy} onClick={close}>
          Cancel
        </button>
        <button
          className="button primary"
          disabled={!chosen.size || busy}
          onClick={() => save([...chosen])}
        >
          {busy ? "Saving…" : "Import " + chosen.size + " rows"}
          <ArrowRight size={16} />
        </button>
      </div>
    </dialog>
  );
}
