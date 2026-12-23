import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { pickFallbackGradient } from "../components/FilmCard";
import { useAuth } from "../context/AuthContext";
import { getPopular } from "../lib/api";

export default function SignInPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { user, signInWithEmail, consumeReturnTo } = useAuth();

  const nextPath = searchParams.get("next") || "/film/157336";

  const [email, setEmail] = useState("");
  const [sending, setSending] = useState(false);
  const [sentTo, setSentTo] = useState("");
  const [error, setError] = useState("");
  const [posters, setPosters] = useState([]);

  useEffect(() => {
    if (user) {
      const target = consumeReturnTo() || nextPath;
      navigate(target, { replace: true });
    }
  }, [user, navigate, nextPath, consumeReturnTo]);

  useEffect(() => {
    const controller = new AbortController();
    getPopular(24, controller.signal)
      .then((json) => setPosters(json.results || []))
      .catch(() => {});
    return () => controller.abort();
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    const cleaned = email.trim();
    if (!cleaned || !cleaned.includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }
    setSending(true);
    setError("");
    try {
      await signInWithEmail(cleaned, nextPath);
      setSentTo(cleaned);
    } catch (err) {
      setError(err.message || "Could not send sign-in link. Please try again.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="relative flex min-h-[calc(100vh-80px)] items-center overflow-hidden px-4 py-24 sm:px-8">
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

      {/* Sign in card (right-aligned on desktop, centered on phone) */}
      <div className="relative z-10 mx-auto w-full max-w-[400px] md:ml-auto md:mr-10 lg:mr-20">
        <div className="rounded-3xl border border-white/12 bg-[#161411]/95 p-7 shadow-2xl backdrop-blur-xl sm:p-9">
          <span className="inline-block rounded-full border border-white/15 bg-black/30 px-3 py-1 text-[10px] font-medium uppercase tracking-[0.18em] text-[#b9b2a5]">
            Sign in
          </span>

          {sentTo ? (
            <div className="mt-5">
              <h1 className="font-display text-4xl leading-tight text-[#f4f1ea] sm:text-5xl">
                Check your email.
              </h1>
              <p className="mt-3 text-sm leading-relaxed text-[#b9b2a5]">
                We sent a sign-in link to{" "}
                <span className="font-medium text-[#f4f1ea]">{sentTo}</span>.
                Click the link in your inbox to continue — no password needed.
              </p>
              <button
                type="button"
                onClick={() => {
                  setSentTo("");
                  setError("");
                }}
                className="mt-6 w-full rounded-full border border-white/18 py-2.5 text-sm font-medium text-[#f4f1ea] transition hover:border-white/40 hover:bg-white/5"
              >
                Use a different email
              </button>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-5">
              <h1 className="font-display text-4xl leading-tight text-[#f4f1ea] sm:text-5xl">
                Welcome back.
              </h1>
              <p className="mt-3 text-sm leading-relaxed text-[#b9b2a5]">
                Enter your email and we’ll send you a link to sign in. No
                password needed.
              </p>

              <label
                htmlFor="signin-email"
                className="mt-6 block text-xs font-medium text-[#c7c0b3]"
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

              {error && (
                <p className="mt-3 text-xs leading-relaxed text-[#f0a470]">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={sending}
                className="mt-5 w-full rounded-full bg-[#e6b061] py-3 text-sm font-semibold text-[#11100d] transition hover:bg-[#f0be74] disabled:opacity-60"
              >
                {sending ? "Sending link…" : "Continue"}
              </button>

              <div className="mt-6 border-t border-white/10 pt-5 text-center text-xs text-[#9e978b]">
                New here? You’ll pick a few films you love next.
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
