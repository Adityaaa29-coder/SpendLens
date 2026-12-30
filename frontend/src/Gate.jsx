import React, { useState, useEffect, useRef } from "react";
import {
  ChartNoAxesCombined,
  ArrowRight,
  Eye,
  EyeOff,
  LoaderCircle,
} from "lucide-react";
import "./gate.css";

export default function Gate({ Dashboard }) {
  const [user, setUser] = useState(null),
    [mode, setMode] = useState("login"),
    [loading, setLoading] = useState(true),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [visible, setVisible] = useState(false);
  const bus=useRef(null);
  const signup = mode === "signup";
  function reset() {
    window.activeAccount = null;
    setUser(null);
    setMode("login");
    setVisible(false);
  }
  function enter(profile) {
    window.activeAccount = profile.id;
    setUser(profile);
    setError("");
  }
  useEffect(() => {
    const channel = bus.current = new BroadcastChannel("spendlens-auth");
    channel.onmessage = () => {
      reset();
      setError("Your account changed in another tab. Refresh to continue.");
    };
    const expired = () => {
      reset();
      setError("Session changed. Please sign in again.");
    };
    window.addEventListener("signed-out", expired);
    fetch("/api/auth/me")
      .then(async (r) => {
        if (r.ok) enter(await r.json());
        else if (r.status !== 401) throw Error();
      })
      .catch(() => setError("Cannot reach the server. Refresh to retry."))
      .finally(() => setLoading(false));
    return () => {
      channel.close();
      window.removeEventListener("signed-out", expired);
    };
  }, []);
  async function authenticate(action, payload) {
    setBusy(true);
    setError("");
    try {
      const res = await fetch("/api/auth/" + action, {
        method: "POST",
        headers: { "X-SpendLens": "1", "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (action === "logout" && res.status === 401) {
        reset();
        return;
      }
      const result = await res.json();
      if (!res.ok)
        throw Error(
          typeof result.detail === "string"
            ? result.detail
            : "Check your details and try again.",
        );
      if (action === "logout") reset();
      else enter(result);
      bus.current.postMessage("changed");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  if (loading)
    return (
      <div className="loading">
        <LoaderCircle className="spin" /> Opening SpendLens…
      </div>
    );
  if (user)
    return (
      <>
        {error && (
          <div role="alert" className="banner error">
            {error}
          </div>
        )}
        <Dashboard user={user} logout={() => authenticate("logout", {})} />
      </>
    );
  return (
    <div className="gate">
      <section className="story">
        <div className="brand">
          <div className="logo">
            <ChartNoAxesCombined size={25} />
          </div>
          <strong>SpendLens.</strong>
        </div>
        <div className="pitch">
          <h2>
            Every rupee,
            <br />
            <em>in focus.</em>
          </h2>
          <p>
            Trace your spending, match refunds and see how your month adds up.
          </p>
        </div>
        <svg
          viewBox="0 0 600 280"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          {Array.from({ length: 26 }, (_, i) => (
            <path
              key={i}
              d={`M-20 ${110 + i * 7} C130 ${20 + i * 11},210 ${300 - i * 3},340 ${150 + i * 5} S510 ${-40 + i * 7},650 ${70 + i * 10}`}
              fill="none"
              stroke="#95e8c3"
              strokeOpacity={0.55 - i * 0.014}
            />
          ))}
        </svg>
      </section>
      <section className="entry">
        <form
          key={mode}
          onSubmit={(e) => {
            e.preventDefault();
            authenticate(
              mode,
              Object.fromEntries(new FormData(e.currentTarget)),
            );
          }}
        >
          <h1>{signup ? "Create your account" : "Welcome back"}</h1>
          <p>
            {signup
              ? "Set up your personal SpendLens workspace."
              : "Sign in to your SpendLens workspace."}
          </p>
          {signup && (
            <label>
              Name
              <input
                name="name"
                autoComplete="name"
                required
                maxLength={60}
                placeholder="Your name"
              />
            </label>
          )}
          <label>
            Email address
            <input
              type="email"
              name="email"
              autoComplete="email"
              required
              maxLength={254}
              placeholder="you@example.com"
            />
          </label>
          <label>
            Password
            <div className="pw">
              <input
                type={visible ? "text" : "password"}
                name="password"
                autoComplete={signup ? "new-password" : "current-password"}
                minLength={signup ? 12 : 1}
                maxLength={128}
                placeholder={
                  signup ? "At least 12 characters" : "Enter your password"
                }
                required
              />
              <button
                type="button"
                aria-label={visible ? "Hide password" : "Show password"}
                onClick={() => setVisible(!visible)}
              >
                {visible ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
          </label>
          {error && <p role="alert">{error}</p>}
          <button className="button primary" disabled={busy}>
            {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}
            <ArrowRight size={17} />
          </button>
          <div className="swap">
            {signup ? "Already registered?" : "New to SpendLens?"}{" "}
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setMode(signup ? "login" : "signup");
                setError("");
                setVisible(false);
              }}
            >
              {signup ? "Sign in" : "Create account"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
