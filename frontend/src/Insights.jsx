import React, { useState, useEffect } from "react";
import {
  ArrowRight,
  Download,
  ScanSearch,
  ChartNoAxesCombined,
} from "lucide-react";
import "./insights.css";
const date = (m) =>
  new Date(m + "-01T00:00:00").toLocaleDateString("en-IN", {
    month: "short",
    year: "numeric",
  });
export default function Insights({ month, money, request, inspect }) {
  const [d, setData] = useState(null),
    [q, setQ] = useState(""),
    [answer, setAnswer] = useState(null),
    [error, setError] = useState(""),
    [pending, setPending] = useState(false);
  const base = "/api/insights?" + (month ? "month=" + month : "");
  useEffect(() => {
    request(base)
      .then(setData)
      .catch((e) => setError(e.message));
  }, [base]);
  async function ask(value) {
    if (pending || !value.trim()) return;
    setQ(value);
    setAnswer(null);
    setError("");
    setPending(true);
    try {
      setAnswer(await request(base + "&question=" + encodeURIComponent(value)));
    } catch (e) {
      setError(e.message);
    } finally {
      setPending(false);
    }
  }
  if (!d) return <p className="loading">{error || "Analysing your ledger…"}</p>;
  const peak = Math.max(
    1,
    ...d.series.map((x) => x.amount || 0),
    d.forecast?.amount || 0,
  );
  const row = (r, caption) => (
    <button className="mlrow" key={r.id} onClick={() => inspect(r.id)}>
      <span>
        <strong>{r.merchant}</strong>
        <small>
          {r.date} · {caption}
        </small>
      </span>
      <b>
        {r.type === "refund" ? "+" : ""}
        {money(r.amount_paise)}
      </b>
      <ArrowRight size={15} />
    </button>
  );
  return (
    <div className="ml">
      <div className="mlhead">
        <span>
          {month ? date(month) : "All time"} · {d.count} debits through{" "}
          {d.series.length ? date(d.series.at(-1).month) : "this period"}
        </span>
        <a href="/api/ml-demo">
          <Download size={15} /> Download sample CSV
        </a>
      </div>
      <div className="mlgrid">
        <section className="panel future">
          <div className="mlheading">
            <ChartNoAxesCombined size={20} />
            Monthly debits
          </div>
          <div className="mllarge">
            {d.forecast ? money(d.forecast.amount) : "More history needed"}
          </div>
          <p>
            {d.forecast
              ? "Estimate for " + date(d.forecast.month)
              : "Import three consecutive months of payments to see an estimate."}
          </p>
          {!!d.series.length && (
            <div className="mlbars">
              {[...d.series, ...(d.forecast ? [d.forecast] : [])].map(
                (x, i) => (
                  <div
                    key={x.month}
                    title={
                      x.month +
                      " · " +
                      (x.amount === null ? "No data" : money(x.amount))
                    }
                  >
                    <div
                      style={{
                        height: Math.max(2, (100 * x.amount) / peak) + "%",
                      }}
                      className={
                        i === 6
                          ? "futurebar"
                          : x.amount === null
                            ? "blankbar"
                            : ""
                      }
                    />
                    <small>{date(x.month).split(" ")[0]}</small>
                  </div>
                ),
              )}
            </div>
          )}
          <p className="mlnote">
            {d.forecast
              ? "Weighted average of the last three months (1 : 2 : 3). The striped bar is the estimate. Partial statements can skew it."
              : "Missing months are left blank."}
          </p>
        </section>
        <section className="panel">
          <div className="mlheading">
            <ScanSearch size={20} />
            Ask SpendLens
          </div>
          <p>
            Search {month ? date(month) : "all transactions"} by merchant,
            category or total.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(q);
            }}
          >
            <input
              aria-label="Expense question"
              value={q}
              maxLength={160}
              onChange={(e) => setQ(e.target.value)}
              placeholder="How much did I spend on food?"
            />
            <button
              className="button primary"
              disabled={pending || !q.trim()}
              aria-label="Submit question"
            >
              <ArrowRight size={18} />
            </button>
          </form>
          <div className="mlchips">
            {[
              "Spending on food",
              "Largest payment",
              "Net spending",
              "Total refunds",
            ].map((v) => (
              <button key={v} disabled={pending} onClick={() => ask(v)}>
                {v}
              </button>
            ))}
          </div>
          {error && <p role="alert">{error}</p>}
          {answer ? (
            <div aria-live="polite">
              <div className="mlanswer">
                <span>
                  {answer.label} · {answer.count} {answer.count===1?"record":"records"}
                </span>
                <strong>
                  {answer.count ? money(answer.amount) : "No matches"}
                </strong>
              </div>
              {answer.matches.map((r) => row(r, r.id))}
              {answer.count > 5 && <p>Showing the latest five matches.</p>}
            </div>
          ) : (
            <p className="mlnote">
              For a specific merchant, try “Spending at Cafe”. Choose a month
              above to narrow your search.
            </p>
          )}
        </section>
        <section className="panel">
          <div className="mlheading">Unusual payments</div>
          <p>
            Isolation Forest compares payment sizes and category patterns.
            Review these amounts individually.
          </p>
          {d.outliers.map((r) => row(r, "Category median " + money(r.median)))}
          {!d.outliers.length && (
            <div className="mlanswer">
              {d.count < 20
                ? "At least 20 debits needed."
                : "No unusually high payments flagged."}
            </div>
          )}
        </section>
        <section className="panel">
          <div className="mlheading">Largest spending category</div>
          {d.leader ? (
            <>
              <div className="mllarge">{d.leader.category}</div>
              <p>
                {money(d.leader.amount)} · {d.leader.percent}% of gross spending
              </p>
              <div className="mlmeter">
                <div style={{ width: d.leader.percent + "%" }} />
              </div>
            </>
          ) : (
            <p>No debits in this period.</p>
          )}
          <p className="mlnote">
            New merchants are classified locally. Saved category rules take
            priority over model suggestions.
          </p>
        </section>
      </div>
    </div>
  );
}
