import React, { useState } from "react";

const rupees = (n) =>
  "₹" + (n / 100).toLocaleString("en-IN", { maximumFractionDigits: 2 });
export default function Trend({ daily, month }) {
  const [mode, setMode] = useState("Total");
  const [hover, setHover] = useState(null);
  const dates = new Map(daily.map((d) => [d.date, d.gross]));
  const first = month ? month + "-01" : daily[0].date;
  const last = month
    ? new Date(Date.UTC(+month.slice(0, 4), +month.slice(5), 0))
        .toISOString()
        .slice(0, 10)
    : daily.at(-1).date;
  const days =
    Math.round((Date.parse(last) - Date.parse(first)) / 86400000) + 1;
  const entries =
    days > 730
      ? daily.map((v) => v.date)
      : Array.from({ length: days }, (_, i) =>
          new Date(Date.parse(first) + 86400000 * i).toISOString().slice(0, 10),
        );
  let sum = 0;
  const points = entries.map((date) => {
    const debit = dates.get(date) || 0;
    sum += debit;
    return { date, value: mode === "Total" ? sum : debit };
  });
  const max = Math.max(100, ...points.map((p) => p.value));
  const unit = 10 ** Math.floor(Math.log10(max / 4));
  const ceiling = Math.ceil(max / 4 / unit) * unit * 4;
  const x = (i) => (points.length === 1 ? 50 : (i * 100) / (points.length - 1));
  const y = (i) => 100 - (100 * points[i].value) / ceiling;
  const path = points
    .map((p, i) => (i ? "L" : "M") + x(i) + "," + y(i))
    .join(" ");
  const ticks = [
    ...new Set(
      Array.from({ length: Math.min(points.length, 6) }, (_, i) =>
        Math.round(
          (i * (points.length - 1)) /
            Math.min(5, Math.max(1, points.length - 1)),
        ),
      ),
    ),
  ];
  const index = hover !== null && points[hover] ? hover : points.length - 1;
  return (
    <section className="panel trend">
      <div className="panel-head">
        <div>
          <h2>Spending trend</h2>
          <p>{mode === "Total" ? "Cumulative debits" : "Debits per day"}</p>
        </div>
        <div className="switch">
          {["Total", "Daily"].map((m) => (
            <button
              key={m}
              aria-pressed={mode === m}
              onClick={() => setMode(m)}
            >
              {m}
            </button>
          ))}
        </div>
      </div>
      <div
        className="graph"
        tabIndex={0}
        role="group"
        aria-label="Spending chart. Use arrow keys to inspect dates."
        onKeyDown={(e) => {
          if (["ArrowLeft", "ArrowRight"].includes(e.key)) {
            e.preventDefault();
            setHover(
              Math.min(
                points.length - 1,
                Math.max(0, index + (e.key === "ArrowRight" ? 1 : -1)),
              ),
            );
          }
        }}
        onBlur={() => setHover(null)}
        onPointerLeave={() => setHover(null)}
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setHover(
            Math.round(((e.clientX - r.left) / r.width) * (points.length - 1)),
          );
        }}
      >
        {[0, 1, 2, 3, 4].map((t) => (
          <div key={t} className="rule" style={{ top: t * 25 + "%" }}>
            <span>{rupees((ceiling * (4 - t)) / 4)}</span>
          </div>
        ))}
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="wash" x1="0" x2="0" y1="0" y2="1">
              <stop stopColor="#199977" stopOpacity=".23" />
              <stop offset="1" stopColor="#199977" stopOpacity=".01" />
            </linearGradient>
          </defs>
          <path d={path + " L100,100 L0,100 Z"} fill="url(#wash)" />
          <path
            d={path}
            fill="none"
            stroke="#168061"
            vectorEffect="non-scaling-stroke"
            strokeWidth="2.6"
            strokeLinejoin="round"
          />
        </svg>
        {ticks.map((i) => (
          <small key={i} style={{ left: x(i) + "%" }}>
            {new Date(points[i].date + "T00:00:00").toLocaleDateString(
              "en-GB",
              { day: "numeric", month: "short" },
            )}
          </small>
        ))}
        <i
          className="spot"
          style={{ left: x(index) + "%", top: y(index) + "%" }}
        />
        {hover !== null && (
          <output
            style={{
              left: Math.max(20, Math.min(80, x(index))) + "%",
              top: y(index) + "%",
            }}
          >
            {points[index].date} · {rupees(points[index].value)}
          </output>
        )}
      </div>
    </section>
  );
}
