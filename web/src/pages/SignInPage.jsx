import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { pickFallbackGradient } from "../components/FilmCard";
import { useAuth } from "../context/AuthContext";
import { getPopular } from "../lib/api";

function PasswordInput({ id, value, onChange, placeholder, autoComplete }) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="relative mt-2">
      <input
        id={id}
        type={visible ? "text" : "password"}
        autoComplete={autoComplete}
        required
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        className="w-full rounded-full border border-white/18 bg-[#0e0d0b] py-3 pl-4 pr-16 text-sm text-[#f4f1ea] placeholder-[#6f695f] transition focus:border-[#e6b061]/70 focus:outline-none"
      />
      <button
        type="button"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? "Hide password" : "Show password"}
        className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full px-2 py-1 text-[11px] font-medium text-[#9e978b] transition hover:text-[#f4f1ea]"
      >
        {visible ? "Hide" : "Show"}
      </button>
    </div>
  );
}

export default function SignInPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const {
    user,
    isRecovery,
    feedbackLoaded,
    needsOnboarding,
    signInWithEmail,
    signInWithPassword,
    signUpWithPassword,
    sendPasswordReset,
    consumeReturnTo,
  } = useAuth();

  const nextPath = searchParams.get("next") || "/film/157336";

  // mode: "login" | "signup" | "magic" | "forgot"
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [posters, setPosters] = useState([]);

  useEffect(() => {
    if (isRecovery) {
      navigate("/reset-password", { replace: true });
      return;
    }
    if (user && feedbackLoaded) {
      if (needsOnboarding) {
        consumeReturnTo();
        navigate("/onboarding", { replace: true });
        return;
      }
      const target = consumeReturnTo() || nextPath;
      navigate(target, { replace: true });
    }
  }, [user, feedbackLoaded, needsOnboarding, isRecovery, navigate, nextPath, consumeReturnTo]);

  useEffect(() => {
    const controller = new AbortController();
    getPopular(24, controller.signal)
      .then((json) => setPosters(json.results || []))
      .catch(() => {});
    return () => controller.abort();
  }, []);

  function switchMode(nextMode) {
    setMode(nextMode);
    setError("");
    setNotice("");
    setPassword("");
  }

  async function handleSubmit(e) {
    e.preventDefault();
    const cleanedEmail = email.trim();
    if (!cleanedEmail || !cleanedEmail.includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }

    if (mode === "signup" && password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }

    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      if (mode === "login") {
        await signInWithPassword(cleanedEmail, password, nextPath);
        // onAuthStateChange navigates automatically
      } else if (mode === "signup") {
        await signUpWithPassword(cleanedEmail, password, nextPath);
        setNotice("Check your email to confirm your account.");
        setPassword("");
      } else if (mode === "magic") {
        await signInWithEmail(cleanedEmail, nextPath);
        setNotice(
          `Check your email. We sent a sign-in link to ${cleanedEmail}.`
        );
      } else if (mode === "forgot") {
        await sendPasswordReset(cleanedEmail);
        setNotice(
          "If an account exists for that email, we sent a link to set or reset your password."
        );
      }
    } catch (err) {
      setError(err.message || "Something went wrong. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  const isTabMode = mode === "login" || mode === "signup";

  return (
    <div className="relative flex min-h-[calc(100vh-80px)] items-center overflow-x-hidden px-3.5 py-20 sm:px-8 sm:py-24">
      {/* Tilted dark poster collage background */}
      <div
        className="pointer-events-none fixed inset-0 overflow-hidden opacity-25"
        aria-hidden="true"
      >
        <div className="grid -rotate-12 scale-125 grid-cols-4 gap-3 sm:grid-cols-6 sm:gap-4">
          {(posters.length > 0 ? posters : Array.from({ length: 24 })).map(
            (item, idx) => (
              <div
                key={item?.tmdb_id ?? idx}
                className={`aspect-[2/3] overflow-hidden rounded-xl border border-white/10 bg-gradient-to-b ${pickFallbackGradient(item?.tmdb_id ?? idx)}`}
              >
                {item?.poster_url && (
                  <img
                    src={item.poster_url}
                    alt=""
                    loading="lazy"
                    className="h-full w-full object-cover"
                  />
                )}
              </div>
            )
          )}
        </div>
        <div className="absolute inset-0 bg-gradient-to-r from-[#0e0d0b]/85 via-[#0e0d0b]/75 to-[#0e0d0b]/95" />
      </div>

      {/* Sign in card */}
      <div className="relative z-10 mx-auto w-full max-w-[400px] md:ml-auto md:mr-10 lg:mr-20">
        <div className="rounded-3xl border border-white/12 bg-[#161411]/95 p-5 shadow-2xl backdrop-blur-xl sm:p-8">
          <span className="inline-block rounded-full border border-white/15 bg-black/30 px-3 py-1 text-[10px] font-medium uppercase tracking-[0.18em] text-[#b9b2a5]">
            {mode === "signup"
              ? "Create account"
              : mode === "forgot"
                ? "Reset password"
                : mode === "magic"
                  ? "Sign-in link"
                  : "Sign in"}
          </span>

          {/* Two tabs: Log in | Create account */}
          {isTabMode && (
            <div className="mt-4 grid grid-cols-2 rounded-full border border-white/12 bg-[#0e0d0b] p-1">
              <button
                type="button"
                onClick={() => switchMode("login")}
                className={`rounded-full py-2 text-xs font-medium transition ${
                  mode === "login"
                    ? "bg-[#e6b061] text-[#11100d]"
                    : "text-[#9e978b] hover:text-[#f4f1ea]"
                }`}
              >
                Log in
              </button>
              <button
                type="button"
                onClick={() => switchMode("signup")}
                className={`rounded-full py-2 text-xs font-medium transition ${
                  mode === "signup"
                    ? "bg-[#e6b061] text-[#11100d]"
                    : "text-[#9e978b] hover:text-[#f4f1ea]"
                }`}
              >
                Create account
              </button>
            </div>
          )}

          {notice ? (
            <div className="mt-5">
              <h1 className="font-display text-4xl leading-tight text-[#f4f1ea]">
                Check your email.
              </h1>
              <p className="mt-3 text-sm leading-relaxed text-[#b9b2a5]">
                {notice}
              </p>
              <button
                type="button"
                onClick={() => switchMode("login")}
                className="mt-6 w-full rounded-full border border-white/18 py-2.5 text-sm font-medium text-[#f4f1ea] transition hover:border-white/40 hover:bg-white/5"
              >
                Back to log in
              </button>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-5">
              <h1 className="font-display text-4xl leading-tight text-[#f4f1ea]">
                {mode === "signup"
                  ? "Join CineMatch."
                  : mode === "forgot"
                    ? "Reset password."
                    : mode === "magic"
                      ? "Sign-in link."
                      : "Welcome back."}
              </h1>
              <p className="mt-2.5 text-sm leading-relaxed text-[#b9b2a5]">
                {mode === "signup"
                  ? "Create an account with your email and a password of at least 8 characters."
                  : mode === "forgot"
                    ? "Enter your email and we’ll send a link to set or reset your password."
                    : mode === "magic"
                      ? "Enter your email and we’ll send you a one-time link to sign in."
                      : "Log in with your email and password."}
              </p>

              <label
                htmlFor="signin-email"
                className="mt-5 block text-xs font-medium text-[#c7c0b3]"
              >
                Email
              </label>
              <input
                id="signin-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (error) setError("");
                }}
                placeholder="you@example.com"
                className="mt-2 w-full rounded-full border border-white/18 bg-[#0e0d0b] px-4 py-3 text-sm text-[#f4f1ea] placeholder-[#6f695f] transition focus:border-[#e6b061]/70 focus:outline-none"
              />

              {isTabMode && (
                <>
                  <div className="mt-4 flex items-center justify-between">
                    <label
                      htmlFor="signin-password"
                      className="text-xs font-medium text-[#c7c0b3]"
                    >
                      Password
                    </label>
                    {mode === "login" && (
                      <button
                        type="button"
                        onClick={() => switchMode("forgot")}
                        className="text-xs text-[#e6b061] hover:underline"
                      >
                        Forgot password?
                      </button>
                    )}
                  </div>
                  <PasswordInput
                    id="signin-password"
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (error) setError("");
                    }}
                    placeholder={
                      mode === "signup"
                        ? "At least 8 characters"
                        : "Enter your password"
                    }
                    autoComplete={
                      mode === "signup" ? "new-password" : "current-password"
                    }
                  />
                </>
              )}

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
                {submitting
                  ? "Please wait…"
                  : mode === "signup"
                    ? "Create account"
                    : mode === "forgot"
                      ? "Send reset link"
                      : mode === "magic"
                        ? "Send sign-in link"
                        : "Log in"}
              </button>

              <div className="mt-5 border-t border-white/10 pt-4 text-center">
                {mode === "magic" || mode === "forgot" ? (
                  <button
                    type="button"
                    onClick={() => switchMode("login")}
                    className="text-xs text-[#9e978b] transition hover:text-[#f4f1ea]"
                  >
                    Back to email and password
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => switchMode("magic")}
                    className="text-xs text-[#9e978b] transition hover:text-[#e6b061]"
                  >
                    Email me a sign-in link instead
                  </button>
                )}
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
