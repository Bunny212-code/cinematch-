import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { pickFallbackGradient } from "../components/FilmCard";
import { useAuth } from "../context/AuthContext";
import {
  formatLanguage,
  getOnboardingFilms,
  postOnboarding,
} from "../lib/api";

const MIN_PICKS = 5;
const MAX_PICKS = 10;
const QUICK_LANGS = ["en", "te", "hi", "ta", "ko", "ja"];

function labelCase(code) {
  const upper = formatLanguage(code);
  return upper ? upper.charAt(0) + upper.slice(1).toLowerCase() : code;
}

function OnboardingCard({ item, selected, onToggle }) {
  const [imgFailed, setImgFailed] = useState(false);
  const hasPoster = Boolean(item.poster_url) && !imgFailed;

  return (
    <button
      type="button"
      onClick={() => onToggle(item.tmdb_id)}
      aria-pressed={selected}
      className={`group relative block w-full overflow-hidden rounded-xl border text-left transition focus:outline-none ${
        selected
          ? "border-[#e6b061] ring-2 ring-[#e6b061]"
          : "border-white/12 hover:border-white/35"
      }`}
    >
      <div className="relative aspect-[2/3] w-full bg-[#171512]">
        {hasPoster ? (
          <img
            src={item.poster_url}
            alt={item.title}
            loading="lazy"
            onError={() => setImgFailed(true)}
            className={`h-full w-full object-cover transition duration-200 ${
              selected ? "scale-[1.02] brightness-95" : "group-hover:scale-[1.03]"
            }`}
          />
        ) : (
          <>
            <div
              className={`h-full w-full bg-gradient-to-b ${pickFallbackGradient(item.tmdb_id)}`}
            />
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-2/5 bg-gradient-to-t from-black/90 to-transparent" />
            <p className="absolute inset-x-0 bottom-0 p-2.5 text-xs font-semibold leading-snug text-[#f4f1ea]">
              {item.title}
            </p>
          </>
        )}

        {/* Amber check mark when selected */}
        {selected && (
          <span
            aria-hidden="true"
            className="absolute right-2 top-2 flex h-6 w-6 items-center justify-center rounded-full bg-[#e6b061] text-[#11100d] shadow-lg"
          >
            <svg width="13" height="10" viewBox="0 0 13 10" fill="none">
              <path
                d="M1.5 5.2L4.8 8.4L11.5 1.7"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </span>
        )}
      </div>
    </button>
  );
}

export default function OnboardingPage() {
  const navigate = useNavigate();
  const { session, user, markOnboardingDone, refreshFeedback } = useAuth();

  const [films, setFilms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [lang, setLang] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedIds, setSelectedIds] = useState([]);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  // Debounce search text
  useEffect(() => {
    const t = setTimeout(() => setSearchQuery(searchInput.trim()), 250);
    return () => clearTimeout(t);
  }, [searchInput]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    getOnboardingFilms({ language: lang, q: searchQuery }, controller.signal)
      .then((json) => setFilms(json.items || []))
      .catch((err) => {
        if (err.name === "AbortError") return;
        setError(err.message || "Could not load films.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [lang, searchQuery]);

  function handleToggle(tmdbId) {
    setMessage("");
    setError("");
    setSelectedIds((prev) => {
      if (prev.includes(tmdbId)) {
        return prev.filter((id) => id !== tmdbId);
      }
      if (prev.length >= MAX_PICKS) {
        setMessage(`You can pick up to ${MAX_PICKS} films. Unselect one to swap.`);
        return prev;
      }
      return [...prev, tmdbId];
    });
  }

  function handleSkip() {
    markOnboardingDone();
    navigate("/", { replace: true });
  }

  async function handleContinue() {
    if (selectedIds.length < MIN_PICKS || saving) return;
    if (!user || !session?.access_token) {
      navigate("/signin?next=/onboarding");
      return;
    }
    setSaving(true);
    setError("");
    setMessage("");
    try {
      await postOnboarding(session.access_token, selectedIds);
      markOnboardingDone();
      await refreshFeedback();
      navigate("/", { replace: true });
    } catch (err) {
      setError(err.message || "Could not save your picks. Please try again.");
      setSaving(false);
    }
  }

  const count = selectedIds.length;
  const remaining = Math.max(0, MIN_PICKS - count);
  const canContinue = count >= MIN_PICKS && !saving;

  return (
    <main className="mx-auto min-h-screen max-w-6xl overflow-x-hidden px-3.5 pb-40 pt-20 sm:px-8 sm:pb-36 sm:pt-24">
      <span className="inline-block rounded-full border border-white/15 bg-black/30 px-3 py-1 text-[10px] font-medium uppercase tracking-[0.18em] text-[#b9b2a5]">
        Getting started
      </span>

      <h1 className="font-display mt-3 text-4xl leading-tight text-[#f4f1ea] sm:text-5xl lg:text-6xl">
        Pick 5 to 10 films you love.
      </h1>
      <p className="mt-2 text-sm text-[#9e978b]">
        The more you pick, the better your recommendations.
      </p>

      {/* Search + language chips */}
      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
        <div className="flex w-full items-center gap-2.5 rounded-full border border-white/15 bg-[#151310] px-4 py-2 sm:w-64">
          <svg
            width="15"
            height="15"
            viewBox="0 0 24 24"
            fill="none"
            className="shrink-0 text-[#8f887c]"
            aria-hidden="true"
          >
            <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="1.8" />
            <path
              d="M20 20L16.4 16.4"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
            />
          </svg>
          <input
            type="text"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Search films…"
            aria-label="Search onboarding films"
            className="w-full bg-transparent text-sm text-[#f4f1ea] placeholder-[#6f695f] focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setLang("")}
            className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
              !lang
                ? "border-[#e6b061] bg-[#e6b061] text-[#11100d]"
                : "border-white/15 bg-white/[0.03] text-[#d6cfc2] hover:border-white/35"
            }`}
          >
            All
          </button>
          {QUICK_LANGS.map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => setLang(lang === code ? "" : code)}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
                lang === code
                  ? "border-[#e6b061] bg-[#e6b061] text-[#11100d]"
                  : "border-white/15 bg-white/[0.03] text-[#d6cfc2] hover:border-white/35"
              }`}
            >
              {labelCase(code)}
            </button>
          ))}
        </div>
      </div>

      {/* Poster grid */}
      {loading ? (
        <div className="mt-7 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 lg:gap-4">
          {Array.from({ length: 12 }).map((_, i) => (
            <div
              key={i}
              className="aspect-[2/3] animate-pulse rounded-xl bg-white/8"
            />
          ))}
        </div>
      ) : films.length === 0 ? (
        <p className="mt-10 text-sm text-[#9e978b]">
          No films matched that search. Try another title or language.
        </p>
      ) : (
        <div className="mt-7 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 lg:gap-4">
          {films.map((item) => (
            <OnboardingCard
              key={item.tmdb_id}
              item={item}
              selected={selectedIds.includes(item.tmdb_id)}
              onToggle={handleToggle}
            />
          ))}
        </div>
      )}

      {/* Sticky bottom progress & action bar */}
      <div className="fixed inset-x-0 bottom-0 z-40 border-t border-white/12 bg-[#0e0d0b]/95 backdrop-blur-xl">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-3.5 py-3.5 sm:flex-row sm:items-center sm:justify-between sm:px-8 sm:py-4">
          <div className="min-w-0 flex-1">
            {/* 10-segment progress bar */}
            <div
              className="flex max-w-xs items-center gap-1"
              role="progressbar"
              aria-valuenow={count}
              aria-valuemin={0}
              aria-valuemax={MAX_PICKS}
            >
              {Array.from({ length: MAX_PICKS }).map((_, i) => (
                <span
                  key={i}
                  className={`h-1 flex-1 rounded-full transition ${
                    i < count ? "bg-[#e6b061]" : "bg-white/15"
                  }`}
                />
              ))}
            </div>
            <p className="mt-1.5 text-xs text-[#b9b2a5]">
              {error ? (
                <span className="text-[#f0a470]">{error}</span>
              ) : message ? (
                <span className="text-[#e6b061]">{message}</span>
              ) : (
                `${count} of ${MAX_PICKS} selected · pick at least ${MIN_PICKS}`
              )}
            </p>
          </div>

          <div className="flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={handleSkip}
              disabled={saving}
              className="px-3 py-2 text-xs font-medium text-[#b9b2a5] transition hover:text-[#f4f1ea] disabled:opacity-50"
            >
              Skip for now
            </button>
            <button
              type="button"
              onClick={handleContinue}
              disabled={!canContinue}
              className={`rounded-full px-5 py-2.5 text-xs font-semibold transition sm:px-6 sm:text-sm ${
                canContinue
                  ? "bg-[#e6b061] text-[#11100d] hover:bg-[#f0be74]"
                  : "cursor-not-allowed border border-white/15 bg-white/5 text-[#8f887c]"
              }`}
            >
              {saving
                ? "Saving your picks…"
                : remaining > 0
                  ? `Pick ${remaining} more`
                  : "Continue"}
            </button>
          </div>
        </div>
      </div>
    </main>
  );
}
