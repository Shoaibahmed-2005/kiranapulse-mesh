"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useState } from "react";

const portalLabels: Record<string, string> = {
  "/orders": "My orders",
  "/seller": "Selling shop",
  "/partner": "Partner shop",
  "/admin": "Platform admin",
};

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const rawReturn = searchParams.get("returnTo") ?? "/orders";
  const returnTo = rawReturn in portalLabels ? rawReturn : "/orders";

  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const response = await fetch("/api/session/local", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password, mode, returnTo }),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        setError(typeof body?.detail === "string" ? body.detail : "Sign-in failed");
        return;
      }
      router.push(typeof body?.redirectTo === "string" ? body.redirectTo : returnTo);
      router.refresh();
    } catch {
      setError("Could not reach the sign-in service. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main
      style={{
        minHeight: "100vh",
        display: "grid",
        placeItems: "center",
        padding: "24px",
        background: "#f6f5f0",
        fontFamily: "system-ui, -apple-system, sans-serif",
      }}
    >
      <section
        style={{
          width: "100%",
          maxWidth: "420px",
          background: "#fff",
          border: "1px solid #e2dfd5",
          borderRadius: "16px",
          padding: "28px",
          boxShadow: "0 12px 32px rgba(20, 32, 24, 0.06)",
        }}
      >
        <Link href="/" style={{ fontWeight: 700, color: "#1d4d3a", textDecoration: "none", fontSize: "14px" }}>
          ← Back to storefront
        </Link>
        <h1 style={{ margin: "14px 0 4px", fontSize: "24px", color: "#17201a" }}>
          {mode === "login" ? "Sign in" : "Create account"}
        </h1>
        <p style={{ margin: "0 0 20px", fontSize: "14px", color: "#526058" }}>
          Continuing to <strong>{portalLabels[returnTo]}</strong>
        </p>

        <form onSubmit={onSubmit} style={{ display: "grid", gap: "14px" }}>
          <label style={{ display: "grid", gap: "6px", fontSize: "14px", color: "#233028" }}>
            Email
            <input
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              style={{
                padding: "10px 12px",
                borderRadius: "8px",
                border: "1px solid #c9c4b8",
                fontSize: "15px",
              }}
            />
          </label>
          <label style={{ display: "grid", gap: "6px", fontSize: "14px", color: "#233028" }}>
            Password
            <input
              type="password"
              required
              minLength={8}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
              style={{
                padding: "10px 12px",
                borderRadius: "8px",
                border: "1px solid #c9c4b8",
                fontSize: "15px",
              }}
            />
          </label>
          {error ? (
            <p role="alert" style={{ margin: 0, fontSize: "13px", color: "#b42318" }}>
              {error}
            </p>
          ) : null}
          <button
            type="submit"
            disabled={submitting}
            style={{
              padding: "11px 16px",
              borderRadius: "8px",
              border: "none",
              background: "#1d4d3a",
              color: "#fff",
              fontWeight: 600,
              fontSize: "15px",
              cursor: submitting ? "wait" : "pointer",
            }}
          >
            {submitting
              ? "Please wait…"
              : mode === "login"
                ? "Sign in"
                : "Create customer account"}
          </button>
        </form>

        <div style={{ marginTop: "16px", fontSize: "13px", color: "#526058", textAlign: "center" }}>
          {mode === "login" ? (
            <>
              New customer?{" "}
              <button
                type="button"
                onClick={() => {
                  setMode("signup");
                  setError(null);
                }}
                style={{ background: "none", border: "none", color: "#1d4d3a", fontWeight: 600, cursor: "pointer", padding: 0 }}
              >
                Create an account
              </button>
            </>
          ) : (
            <>
              Already have an account?{" "}
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                style={{ background: "none", border: "none", color: "#1d4d3a", fontWeight: 600, cursor: "pointer", padding: 0 }}
              >
                Sign in
              </button>
            </>
          )}
        </div>
      </section>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<main style={{ padding: "24px" }}>Loading sign-in…</main>}>
      <LoginForm />
    </Suspense>
  );
}
