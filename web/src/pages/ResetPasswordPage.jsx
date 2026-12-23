import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ResetPasswordPage() {
  const navigate = useNavigate();
  const { user, authLoading, updatePassword } = useAuth();

  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPass, setShowPass] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      await updatePassword(password);
      setDone(true);
      setPassword("");
      setConfirm("");
      setTimeout(() => navigate("/film/157336", { replace: true }), 1500);
    } catch (err) {
      setError(err.message || "Could not update password. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-[calc(100vh-80px)] items-center justify-center px-3.5 py-24 sm:px-8">
      <div className="w-full max-w-[400px] rounded-3xl border border-white/12 bg-[#161411]/95 p-5 shadow-2xl sm:p-8">
        <span className="inline-block rounded-full border border-white/15 bg-black/30 px-3 py-1 text-[10px] font-medium uppercase tracking-[0.18em] text-[#b9b2a5]">
          Password
        </span>

        {done ? (
          <div className="mt-5">
            <h1 className="font-display text-4xl text-[#f4f1ea]">
              Password updated.
            </h1>
            <p className="mt-3 text-sm text-[#b9b2a5]">
              Your new password is saved. Taking you back to CineMatch…
            </p>
          </div>
        ) : authLoading ? (
          <p className="mt-5 text-sm text-[#9e978b]">Checking your reset link…</p>
        ) : !user ? (
          <div className="mt-5">
            <h1 className="font-display text-4xl text-[#f4f1ea]">
              Link expired.
            </h1>
            <p className="mt-3 text-sm text-[#b9b2a5]">
              Open the latest reset link from your email, or request a new one.
            </p>
            <Link
              to="/signin"
              className="mt-6 block w-full rounded-full bg-[#e6b061] py-3 text-center text-sm font-semibold text-[#11100d] transition hover:bg-[#f0be74]"
            >
              Go to sign in
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-5">
            <h1 className="font-display text-4xl leading-tight text-[#f4f1ea]">
              Set a new password.
            </h1>
            <p className="mt-2.5 text-sm text-[#b9b2a5]">
              Choose a password of at least 8 characters for{" "}
              <span className="text-[#f4f1ea]">{user.email}</span>.
            </p>

            <label
              htmlFor="new-password"
              className="mt-5 block text-xs font-medium text-[#c7c0b3]"
            >
              New password
            </label>
            <div className="relative mt-2">
              <input
                id="new-password"
                type={showPass ? "text" : "password"}
                autoComplete="new-password"
                required
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (error) setError("");
                }}
                placeholder="At least 8 characters"
                className="w-full rounded-full border border-white/18 bg-[#0e0d0b] py-3 pl-4 pr-16 text-sm text-[#f4f1ea] placeholder-[#6f695f] focus:border-[#e6b061]/70 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPass((v) => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full px-2 py-1 text-[11px] font-medium text-[#9e978b] hover:text-[#f4f1ea]"
              >
                {showPass ? "Hide" : "Show"}
              </button>
            </div>

            <label
              htmlFor="confirm-password"
              className="mt-4 block text-xs font-medium text-[#c7c0b3]"
            >
              Confirm password
            </label>
            <input
              id="confirm-password"
              type={showPass ? "text" : "password"}
              autoComplete="new-password"
              required
              value={confirm}
              onChange={(e) => {
                setConfirm(e.target.value);
                if (error) setError("");
              }}
              placeholder="Repeat your new password"
              className="mt-2 w-full rounded-full border border-white/18 bg-[#0e0d0b] px-4 py-3 text-sm text-[#f4f1ea] placeholder-[#6f695f] focus:border-[#e6b061]/70 focus:outline-none"
            />

            {error && (
              <p className="mt-3 text-xs leading-relaxed text-[#f0a470]">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="mt-5 w-full rounded-full bg-[#e6b061] py-3 text-sm font-semibold text-[#11100d] transition hover:bg-[#f0be74] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? "Saving…" : "Save password"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
