import Insights from "./Insights";
import Review from "./Review";
import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  CalendarDays,
  ChartNoAxesCombined,
  LayoutDashboard,
  Wallet,
  UploadCloud,
  Target,
  ArrowUpRight,
  ArrowDownLeft,
  ArrowRight,
  ChevronDown,
  Search,
  Download,
  CircleAlert,
  CheckCircle2,
  Menu,
  FileSpreadsheet,
  ReceiptIndianRupee,
  Layers,
  Activity,
  Filter,
  X,
  Plus,
  SlidersHorizontal,
  LoaderCircle,
  History,
  Check,
  Info,
  Trash2,
} from "lucide-react";
import Gate from "./Gate";
import Trend from "./Trend";
import "@fontsource-variable/inter/wght.css";
import "@fontsource-variable/manrope/wght.css";
import "./styles.css";
import "./premium.css";

const money = (n) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
    minimumFractionDigits: 2,
  }).format((n || 0) / 100);
const formatDate = (s) =>
  new Date(s + "T00:00:00").toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
const monthLabel = (s) =>
  s
    ? new Date(s + "-01T00:00:00").toLocaleDateString("en-IN", {
        month: "long",
        year: "numeric",
      })
    : "All time";
const palette = [
  "#11634f",
  "#70b09d",
  "#e8b46b",
  "#809cd1",
  "#c49fd4",
  "#e08970",
  "#9cba77",
  "#a3bbc5",
  "#7a736e",
  "#d6ccab",
];
const tabs = [
  ["Overview", LayoutDashboard],
  ["Insights", Activity],
  ["Transactions", Wallet],
  ["Import history", History],
  ["Budgets", Target],
];
async function request(url, options = {}) {
  const r = await fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      "X-SpendLens": "1",
      "X-Account": String(window.activeAccount),
    },
  });
  if (r.status === 401) window.dispatchEvent(new Event("signed-out"));
  let body;
  try {
    body = await r.json();
  } catch {
    throw new Error("Unexpected server response");
  }
  if (!r.ok)
    throw new Error(
      typeof body.detail === "string"
        ? body.detail
        : "Please check the request",
    );
  return body;
}
const json = (method, payload) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(payload),
});
function Panel({ title, subtitle, action, children, className = "" }) {
  return (
    <section className={"panel " + className}>
      <div className="panel-head">
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
function Empty({
  title = "Nothing to show yet",
  body = "Import a CSV or load the fictional demo to get started.",
}) {
  return (
    <div className="empty">
      <FileSpreadsheet size={28} />
      <strong>{title}</strong>
      <p>{body}</p>
    </div>
  );
}
function App({ user, logout }) {
  const [page, setPage] = useState("Overview"),
    [month, setMonth] = useState(""),
    [data, setData] = useState(null),
    [history, setHistory] = useState([]),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(null),
    [query, setQuery] = useState(""),
    [filter, setFilter] = useState("All"),
    [categoryFilter, setCategoryFilter] = useState(""),
    [edit, setEdit] = useState(null),
    [budget, setBudget] = useState({ category: "Food & dining", amount: "" }),
    [mobile, setMobile] = useState(false);
  useEffect(() => {
    if (notice) {
      const timer = setTimeout(() => setNotice(null), 5200);
      return () => clearTimeout(timer);
    }
  }, [notice]);
  const file = useRef(null);
  const requestSeq = useRef(0);
  async function refresh(m = month) {
    const id = ++requestSeq.current;
    const [summary, imports] = await Promise.all([
      request("/api/summary" + (m ? "?month=" + m : "")),
      request("/api/imports"),
    ]);
    if (id === requestSeq.current) {
      setData(summary);
      setHistory(imports);
    }
  }
  useEffect(() => {
    refresh(month).catch((e) => setError(e.message));
  }, [month]);
  async function perform(fn) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const [statement, setStatement] = useState(null);
  async function importFile(f) {
    if (!f) return;
    file.current.value = "";
    await perform(async () => {
      const form = new FormData();
      form.append("file", f);
      const preview = await request("/api/statements/preview", {
        method: "POST",
        body: form,
      });
      setStatement({ ...preview, file: f });
    });
  }
  function confirmSelection(indices) {
    perform(async () => {
      const form = new FormData();
      form.append("file", statement.file);
      form.append("selected", JSON.stringify(indices));
      const report = await request("/api/statements/confirm", {
        method: "POST",
        body: form,
      });
      setStatement(null);
      setNotice(report);
      setMonth("");
      await refresh("");
      navigate("Overview");
    });
  }
  async function loadDemo() {
    await perform(async () => {
      const report = await request("/api/demo", { method: "POST" });
      setNotice(report);
      setMonth("2027-01");
      await refresh("2027-01");
      navigate("Overview");
    });
  }
  function navigate(p) {
    setPage(p);
    setMobile(false);
    setQuery("");
    setFilter("All");
    setCategoryFilter("");
  }
  function drill(type, category = "") {
    navigate("Transactions");
    setFilter(type);
    setCategoryFilter(category);
  }
  const summary = data || {
    gross: 0,
    refunds: 0,
    net: 0,
    count: 0,
    review_count: 0,
    categories: [],
    daily: [],
    insights: [],
    budgets: [],
    transactions: [],
    months: [],
    category_options: [],
  };
  const now = new Date(),
    currentMonth =
      now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0");
  const monthOptions = [
    ...new Set([currentMonth, ...summary.months, ...(month ? [month] : [])]),
  ]
    .sort()
    .reverse();
  const filtered = summary.transactions
    .filter(
      (t) =>
        (filter === "All" ||
          (filter === "Debits" && t.type === "debit") ||
          (filter === "Refunds" && t.type === "refund") ||
          (filter === "Reconciled" &&
            t.type === "refund" &&
            t.status === "reconciled") ||
          (filter === "Contributing" && t.status !== "review") ||
          (filter === "Review" && t.status === "review")) &&
        (!categoryFilter || t.category === categoryFilter) &&
        [t.merchant, t.id, t.category, t.original_id].some((v) =>
          (v || "").toLowerCase().includes(query.toLowerCase()),
        ),
    )
    .sort((a, b) => b.date.localeCompare(a.date) || b.id.localeCompare(a.id));
  const gross = summary.gross || 1;
  let cumulative = 0;
  const segments = summary.categories
    .filter((c) => c.gross > 0)
    .map((c, i) => {
      let start = cumulative;
      cumulative += (c.gross / gross) * 100;
      return (
        palette[i % palette.length] + " " + start + "% " + cumulative + "%"
      );
    });
  const maxDay = Math.max(1, ...summary.daily.map((v) => v.gross));
  function rowTable(rows, compact = false) {
    return rows.length ? (
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Merchant / ID</th>
              <th>Date</th>
              <th>Category</th>
              <th>Status</th>
              <th className="numeric">Amount</th>
              {!compact && <th />}
            </tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.id}>
                <td>
                  <div className="merchant">
                    <span
                      className={
                        "merchant-icon " + (t.type === "refund" ? "refund" : "")
                      }
                    >
                      {t.type === "refund" ? (
                        <ArrowDownLeft size={17} />
                      ) : (
                        <ReceiptIndianRupee size={17} />
                      )}
                    </span>
                    <span>
                      <strong>{t.merchant}</strong>
                      <small>
                        {t.id}
                        {t.original_id ? " · linked to " + t.original_id : ""}
                      </small>
                    </span>
                  </div>
                </td>
                <td className="muted nowrap">{formatDate(t.date)}</td>
                <td>
                  <span className="category">{t.category}</span>
                </td>
                <td>
                  <span className={"status " + t.status}>
                    {t.status === "review" ? (
                      <CircleAlert size={12} />
                    ) : (
                      <CheckCircle2 size={12} />
                    )}{" "}
                    {t.status === "review"
                      ? "Needs review"
                      : t.type === "refund"
                        ? "Reconciled"
                        : "Recorded"}
                  </span>
                  {t.review_reason && (
                    <small className="review-reason">{t.review_reason}</small>
                  )}
                </td>
                <td
                  className={
                    "numeric amount " + (t.type === "refund" ? "green" : "")
                  }
                >
                  {t.type === "refund" ? "+" : "−"}
                  {money(t.amount_paise)}
                </td>
                {!compact && (
                  <td>
                    {t.type === "debit" && (
                      <button
                        className="icon-btn"
                        title="Edit category"
                        onClick={() => setEdit({ ...t, remember: false })}
                      >
                        <SlidersHorizontal size={16} />
                      </button>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    ) : (
      <Empty
        title="No matching transactions"
        body="Try a different filter or import a CSV."
      />
    );
  }
  return (
    <div className="app">
      {mobile && (
        <button
          className="shade"
          aria-label="Close navigation"
          onClick={() => setMobile(false)}
        />
      )}
      <aside className={"sidebar " + (mobile ? "open" : "")}>
        <div className="brand">
          <div className="logo">
            <ChartNoAxesCombined size={25} />
          </div>
          <div>
            <strong>
              SpendLens<span>.</span>
            </strong>
          </div>
        </div>
        <nav>
          {tabs.map(([label, Icon]) => (
            <button
              key={label}
              className={page === label ? "active" : ""}
              onClick={() => navigate(label)}
            >
              <Icon size={19} />
              {label}
              {page === label && <span className="nav-indicator" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="local">
            <div className="account">
              <strong>{user.name}</strong>
              <small>{user.email}</small>
              <button onClick={logout}>Sign out</button>
            </div>
          </div>
          <div className="intro-actions">
            <a className="button secondary" href="/api/sample">
              <Download size={17} /> Sample CSV
            </a>
            <button
              className="button secondary"
              disabled={busy}
              onClick={loadDemo}
            >
              {busy ? (
                <LoaderCircle className="spin" size={17} />
              ) : (
                <Plus size={17} />
              )}{" "}
              Load demo
            </button>
          </div>
          <a href="/docs" target="_blank" rel="noreferrer">
            Developer API <ArrowUpRight size={14} />
          </a>
        </div>
      </aside>
      <main>
        <header>
          <div className="head-title">
            <button
              className="icon-btn mobile-toggle"
              onClick={() => setMobile(!mobile)}
              aria-label="Toggle navigation"
            >
              <Menu />
            </button>
            <h1>{page === "Overview" ? "Spending overview" : page}</h1>
          </div>
          <div className="header-actions">
            <label className="month-control">
              <CalendarDays size={16} />
              <select
                aria-label="Date range"
                value={month}
                onChange={(e) => setMonth(e.target.value)}
              >
                <option value="">All time</option>
                {monthOptions.map((m) => (
                  <option key={m} value={m}>
                    {monthLabel(m)}
                  </option>
                ))}
              </select>
              <ChevronDown size={14} />
            </label>
            <button
              className="button primary"
              disabled={busy}
              onClick={() => file.current.click()}
            >
              <UploadCloud size={18} /> Import statement
            </button>
            <input
              type="file"
              ref={file}
              accept=".csv,.pdf,text/csv,application/pdf"
              onChange={(e) => importFile(e.target.files[0])}
              hidden
            />
          </div>
        </header>
        <div className="content">
          {statement && (
            <Review
              statement={statement}
              error={error}
              busy={busy}
              money={money}
              close={() => {
                setStatement(null);
                setError("");
              }}
              save={confirmSelection}
            />
          )}
          {error && (
            <div className="banner error">
              <CircleAlert size={19} />
              <span>{error}</span>
              <button className="icon-btn" onClick={() => setError("")}>
                <X size={17} />
              </button>
            </div>
          )}
          {notice && (
            <div className="banner success">
              <CheckCircle2 size={19} />
              <span>
                <strong>Import complete.</strong> {notice.inserted} added,{" "}
                {notice.duplicates} duplicates skipped, {notice.conflicts}{" "}
                conflicts, {notice.invalid} invalid.
              </span>
              <button className="icon-btn" onClick={() => setNotice(null)}>
                <X size={17} />
              </button>
            </div>
          )}
          {!data && (
            <div className="loading">
              <LoaderCircle className="spin" /> Loading workspace…
            </div>
          )}
          {page === "Insights" && data && (
            <Insights
              key={month}
              month={month}
              money={money}
              request={request}
              inspect={(id) => {
                drill("All");
                setQuery(id);
              }}
            />
          )}
          {page === "Overview" && data && (
            <>
              <div className="stats">
                {[
                  [
                    "Net spending",
                    summary.net,
                    Wallet,
                    "primary-stat",
                    "Contributing",
                  ],
                  ["Gross spending", summary.gross, ArrowUpRight, "", "Debits"],
                  ["Refunds", summary.refunds, ArrowDownLeft, "", "Reconciled"],
                  ["Transactions", summary.count, Layers, "", "All"],
                ].map(([label, value, Icon, cls, type]) => (
                  <button
                    key={label}
                    className={"stat " + cls}
                    onClick={() => drill(type)}
                  >
                    <div className="stat-label">
                      <span>{label}</span>
                      <Icon size={19} />
                    </div>
                    <strong>
                      {label === "Transactions"
                        ? value
                        : money(value).replace(/\.00$/, "")}
                    </strong>
                    <div className="stat-bottom">
                      {label === "Net spending"
                        ? "Gross minus refunds"
                        : label === "Transactions"
                          ? summary.review_count + " for review"
                          : type === "Debits"
                            ? summary.transactions.filter(
                                (t) => t.type === "debit",
                              ).length + " payments"
                            : summary.transactions.filter(
                                (t) => t.status === "reconciled",
                              ).length + " matched refunds"}
                      <ArrowRight size={15} />
                    </div>
                  </button>
                ))}
              </div>
              <div className="charts">
                {summary.daily.length ? (
                  <Trend key={month} daily={summary.daily} month={month} />
                ) : (
                  <Panel title="Spending trend">
                    <Empty />
                  </Panel>
                )}
                <Panel
                  title="Category breakdown"
                  subtitle="Share of gross spending"
                  className="category-panel"
                >
                  {segments.length ? (
                    <div className="category-body">
                      <div
                        className="donut"
                        style={{
                          background:
                            "conic-gradient(" + segments.join(",") + ")",
                        }}
                      >
                        <div>
                          <strong>{segments.length}</strong>
                          <small>Categories</small>
                        </div>
                      </div>
                      <div className="legend">
                        {summary.categories
                          .filter((c) => c.gross)
                          .slice(0, 10)
                          .map((c, i) => (
                            <button
                              key={c.category}
                              onClick={() => drill("Debits", c.category)}
                            >
                              <span
                                className="legend-dot"
                                style={{
                                  background: palette[i % palette.length],
                                }}
                              />
                              <span>{c.category}</span>
                              <strong>
                                {Math.round((c.gross / gross) * 1000) / 10}%
                              </strong>
                            </button>
                          ))}
                      </div>
                    </div>
                  ) : (
                    <Empty />
                  )}
                </Panel>
              </div>
              <div className="lower">
                <Panel
                  title="Recent transactions"
                  action={
                    <button
                      className="text-btn"
                      onClick={() => navigate("Transactions")}
                    >
                      View all <ArrowRight size={15} />
                    </button>
                  }
                >
                  {rowTable(filtered.slice(0, 5), true)}
                </Panel>
                <Panel title="Review & insights">
                  <div className="insights">
                    {summary.review_count > 0 && (
                      <button
                        className="insight warning"
                        onClick={() => drill("Review")}
                      >
                        <CircleAlert size={20} />
                        <span>
                          <strong>
                            {summary.review_count} unresolved refund
                            {summary.review_count === 1 ? "" : "s"}
                          </strong>
                          <small>
                            Excluded from spending totals until linked
                            correctly.
                          </small>
                        </span>
                        <ArrowRight size={15} />
                      </button>
                    )}
                    {summary.recurring?.map((i) => (
                      <button
                        className="insight"
                        key={i.ids.join("-")}
                        onClick={() => {
                          drill("Debits");
                          setQuery(i.merchant);
                        }}
                      >
                        <CalendarDays size={20} />
                        <span>
                          <strong>
                            {i.merchant} · {money(i.amount_paise)}
                          </strong>
                          <small>Possible monthly payment</small>
                          <small>
                            {i.dates.map((d) => formatDate(d)).join(" · ")}
                          </small>
                        </span>
                        <ArrowRight size={15} />
                      </button>
                    ))}
                    {summary.insights.map((i) => (
                      <button
                        className="insight"
                        key={i.id}
                        onClick={() => {
                          drill("Debits");
                          setQuery(i.id);
                        }}
                      >
                        <Activity size={20} />
                        <span>
                          <strong>
                            {i.merchant} · {money(i.amount_paise)}
                          </strong>
                          <small>{i.reason}</small>
                        </span>
                        <ArrowRight size={15} />
                      </button>
                    ))}
                    {!summary.recurring?.length &&
                      !summary.review_count &&
                      !summary.insights.length && (
                        <div className="healthy">
                          <CheckCircle2 size={25} />
                          <strong>No review flags</strong>
                          <small>
                            Unlinked refunds and spending outliers will appear
                            here.
                          </small>
                        </div>
                      )}
                  </div>
                </Panel>
              </div>
            </>
          )}
          {page === "Transactions" && data && (
            <Panel
              title={filtered.length + " transactions"}
              subtitle={
                categoryFilter
                  ? "Filtered by " + categoryFilter
                  : "Select a merchant category to refine future imports."
              }
              action={
                categoryFilter && (
                  <button
                    className="button secondary"
                    onClick={() => setCategoryFilter("")}
                  >
                    Clear category
                  </button>
                )
              }
            >
              <div className="toolbar">
                <label className="search">
                  <Search size={18} />
                  <input
                    placeholder="Search merchant, transaction ID..."
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                </label>
                <div className="filters">
                  {[
                    "All",
                    "Debits",
                    "Refunds",
                    "Review",
                    ...(["Reconciled", "Contributing"].includes(filter)
                      ? [filter]
                      : []),
                  ].map((f) => (
                    <button
                      key={f}
                      className={filter === f ? "selected" : ""}
                      onClick={() => setFilter(f)}
                    >
                      {f}
                    </button>
                  ))}
                </div>
              </div>
              {rowTable(filtered)}
            </Panel>
          )}
          {page === "Import history" && data && (
            <Panel
              title="Import activity"
              subtitle="The most recent 20 import attempts that completed"
            >
              {history.length ? (
                <div className="imports">
                  {history.map((h) => (
                    <details key={h.id}>
                      <summary>
                        <span className="merchant-icon">
                          <FileSpreadsheet size={19} />
                        </span>
                        <div className="import-name">
                          <strong>{h.filename}</strong>
                          <small>
                            {h.created_at.replace("T", " ").slice(0, 16)}
                          </small>
                        </div>
                        <span className="status recorded">
                          {h.inserted} added
                        </span>
                        <span className="category">{h.duplicates} skipped</span>
                        <span
                          className={
                            "status " +
                            (h.conflicts + h.invalid ? "review" : "recorded")
                          }
                        >
                          {h.conflicts + h.invalid} issues
                        </span>
                        <ChevronDown size={18} />
                      </summary>
                      {h.issues.length ? (
                        <ul>
                          {h.issues.map((issue, i) => (
                            <li key={i}>
                              Line {issue.line} · {issue.id || "Unknown ID"} —{" "}
                              {issue.reason}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="detail-text">
                          No invalid or conflicting input rows.
                        </p>
                      )}
                    </details>
                  ))}
                </div>
              ) : (
                <Empty />
              )}
            </Panel>
          )}
          {page === "Budgets" && data && (
            <>
              <Panel
                title="Create a monthly budget"
                subtitle="Limits apply to each calendar month. Choose a month above to see usage."
              >
                <form
                  className="budget-form"
                  onSubmit={(e) => {
                    e.preventDefault();
                    perform(async () => {
                      let n = Number(budget.amount);
                      if (
                        !Number.isFinite(n) ||
                        n <= 0 ||
                        Math.abs(n * 100 - Math.round(n * 100)) > 1e-6
                      )
                        throw new Error(
                          "Enter a positive rupee amount with at most two decimal places.",
                        );
                      await request(
                        "/api/budgets/" + encodeURIComponent(budget.category),
                        json("PUT", { amount_paise: Math.round(n * 100) }),
                      );
                      setBudget({ ...budget, amount: "" });
                      if (!month) setMonth(summary.months[0] || currentMonth);
                      await refresh(month || summary.months[0] || currentMonth);
                    });
                  }}
                >
                  <label>
                    Category
                    <select
                      value={budget.category}
                      onChange={(e) =>
                        setBudget({ ...budget, category: e.target.value })
                      }
                    >
                      {summary.category_options.map((c) => (
                        <option key={c}>{c}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Monthly limit (₹)
                    <input
                      type="number"
                      min="0.01"
                      step="0.01"
                      required
                      placeholder="5000"
                      value={budget.amount}
                      onChange={(e) =>
                        setBudget({ ...budget, amount: e.target.value })
                      }
                    />
                  </label>
                  <button className="button primary" disabled={busy}>
                    <Plus size={17} /> Save budget
                  </button>
                </form>
              </Panel>
              <div className="budget-grid">
                {summary.budgets.map((b) => (
                  <Panel
                    key={b.category}
                    title={b.category}
                    action={
                      <button
                        className="icon-btn"
                        title="Remove budget"
                        onClick={() =>
                          perform(async () => {
                            await request(
                              "/api/budgets/" + encodeURIComponent(b.category),
                              { method: "DELETE" },
                            );
                            await refresh();
                          })
                        }
                      >
                        <Trash2 size={17} />
                      </button>
                    }
                  >
                    <div className="budget-amount">
                      <strong>{money(b.used)}</strong>
                      <span>of {money(b.limit)}</span>
                    </div>
                    <div className="progress-track">
                      <div
                        style={{
                          width: Math.min(100, (b.used / b.limit) * 100) + "%",
                        }}
                        className={
                          b.status === "over"
                            ? "over"
                            : b.status === "near"
                              ? "near"
                              : ""
                        }
                      />
                    </div>
                    <div className="budget-foot">
                      <span>{Math.round((b.used / b.limit) * 100)}% used</span>
                      <span
                        className={
                          "status " +
                          (b.status === "over" ? "review" : "recorded")
                        }
                      >
                        {b.status}
                      </span>
                    </div>
                  </Panel>
                ))}
              </div>
              {!summary.budgets.length && (
                <Panel title={month ? "No budgets set" : "Select a month"}>
                  <Empty
                    title={
                      month
                        ? "Create your first budget"
                        : "Choose a month from the header"
                    }
                    body="Budget usage is calculated for a single calendar month."
                  />
                </Panel>
              )}
            </>
          )}
        </div>
      </main>
      {edit && (
        <div className="modal-backdrop" onClick={() => setEdit(null)}>
          <div
            className="modal"
            role="dialog"
            aria-modal="true"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="panel-head">
              <h2>Edit category</h2>
              <button className="icon-btn" onClick={() => setEdit(null)}>
                <X />
              </button>
            </div>
            <p>
              {edit.merchant} · {edit.id} · {money(edit.amount_paise)}
            </p>
            <label>
              Category
              <select
                value={edit.category}
                onChange={(e) => setEdit({ ...edit, category: e.target.value })}
              >
                {summary.category_options.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <label className="remember">
              <input
                type="checkbox"
                checked={edit.remember}
                onChange={(e) =>
                  setEdit({ ...edit, remember: e.target.checked })
                }
              />{" "}
              Remember for future imports from this merchant
            </label>
            <div className="modal-actions">
              <button
                className="button secondary"
                onClick={() => setEdit(null)}
              >
                Cancel
              </button>
              <button
                className="button primary"
                disabled={busy}
                onClick={() =>
                  perform(async () => {
                    await request(
                      "/api/transactions/" +
                        encodeURIComponent(edit.id) +
                        "/category",
                      json("PATCH", {
                        category: edit.category,
                        remember: edit.remember,
                      }),
                    );
                    setEdit(null);
                    await refresh();
                  })
                }
              >
                Save category
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<Gate Dashboard={App} />);
