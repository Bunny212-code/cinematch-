import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { pickFallbackGradient } from "../components/FilmCard";
import { useAuth } from "../context/AuthContext";
import { deleteMyFeedback, formatLanguage, getMyFeedback } from "../lib/api";

function HiddenRowThumb({ item }) {
  const [failed, setFailed] = useState(false);
  const hasPoster = Boolean(item.poster_url) && !failed;
  return (
    <div className="h-16 w-11 shrink-0 overflow-hidden rounded-lg border border-white/10 bg-[#171512]">
      {hasPoster ? (
        <img
          src={item.poster_url}
          alt={item.title}
          loading="lazy"
          onError={() => setFailed(true)}
          className="h-full w-full object-cover"
        />
      ) : (
        <div
          className={`h-full w-full bg-gradient-to-b ${pickFallbackGradient(item.tmdb_id)}`}
        />
      )}
    </div>
  );
}

export default function NotInterestedPage() {
  const navigate = useNavigate();
  const { session, user, authLoading, refreshFeedback } = useAuth();

  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [clearing, setClearing] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!authLoading && !user) {
      navigate("/signin?next=/not-interested", { replace: true });
    }
  }, [authLoading, user, navigate]);

  const loadHidden = useCallback(
    async (signal) => {
      if (!session?.access_token) return;
      setLoading(true);
      setError("");
      try {
        const json = await getMyFeedback(
          session.access_token,
          { sort: "recent", offset: 0, limit: 100 },
          signal
        );
        setItems(json.not_interested || []);
      } catch (err) {
        if (err.name === "AbortError") return;
        setError(err.message || "Could not load hidden films.");
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [session?.access_token]
  );

  useEffect(() => {
    if (!session?.access_token) return;
    const controller = new AbortController();
    loadHidden(controller.signal);
    return () => controller.abort();
  }, [session?.access_token, loadHidden]);

  async function handleUndo(tmdbId) {
    if (!session?.access_token) return;
    const prevItems = items;
    setItems((cur) => cur.filter((x) => x.tmdb_id !== tmdbId));
    setError("");
    try {
      await deleteMyFeedback(session.access_token, tmdbId);
      refreshFeedback();
    } catch (err) {
      setItems(prevItems);
      setError(err.message || "Could not undo hidden film.");
    }
  }

  async function handleClearAll() {
    if (!session?.access_token || clearing) return;
    setClearing(true);
    setError("");
    const snapshot = items;
    try {
      for (const item of snapshot) {
        await deleteMyFeedback(session.access_token, item.tmdb_id);
      }
      setItems([]);
      setConfirmClear(false);
      refreshFeedback();
    } catch (err) {
      setError(err.message || "Could not clear all hidden films.");
      loadHidden();
    } finally {
      setClearing(false);
    }
  }

  if (authLoading || !user) {
    return (
      <main className="mx-auto min-h-[75vh] max-w-4xl px-3.5 pt-24 sm:px-8">
        <div className="h-12 w-56 animate-pulse rounded-xl bg-white/8" />
      </main>
    );
  }

  return (
    <main className="mx-auto min-h-[75vh] max-w-4xl overflow-x-hidden px-3.5 pt-20 sm:px-8 sm:pt-24">
      <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-display text-5xl leading-none text-[#f4f1ea] sm:text-6xl">
            Not interested
          </h1>
          <p className="mt-2 text-sm text-[#9e978b]">
            Films you’ve hidden. We won’t recommend these to you.
          </p>
        </div>

        {items.length > 0 && !confirmClear && (
          <button
            type="button"
            onClick={() => setConfirmClear(true)}
            className="shrink-0 rounded-full border border-white/18 bg-[#161411] px-4 py-2 text-xs font-medium text-[#d6cfc2] transition hover:border-white/40 hover:text-[#f4f1ea]"
          >
            Clear all
          </button>
        )}
      </div>

      {/* Inline confirmation banner for Clear all */}
      {confirmClear && (
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#e6b061]/35 bg-[#191612] px-4 py-3 text-xs text-[#f4f1ea]">
          <span>Unhide all {items.length} hidden films so they can be recommended again?</span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={clearing}
              onClick={() => setConfirmClear(false)}
              className="rounded-full border border-white/18 px-3.5 py-1.5 text-xs text-[#d6cfc2] hover:border-white/40"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={clearing}
              onClick={handleClearAll}
              className="rounded-full bg-[#e6b061] px-3.5 py-1.5 text-xs font-semibold text-[#11100d] hover:bg-[#f0be74] disabled:opacity-60"
            >
              {clearing ? "Clearing…" : "Yes, clear all"}
            </button>
          </div>
        </div>
      )}

      {error && <p className="mt-5 text-sm text-[#f0a470]">{error}</p>}

      {loading ? (
        <div className="mt-8 space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-20 animate-pulse rounded-xl bg-white/8" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <section className="mt-14 flex flex-col items-start">
          <h2 className="font-display text-4xl text-[#f4f1ea]">
            Nothing hidden
          </h2>
          <p className="mt-2 max-w-md text-sm text-[#9e978b]">
            When you mark a film as Not interested, it stays tucked away here and out of your recommendations.
          </p>
          <Link
            to="/"
            className="mt-5 rounded-full bg-[#e6b061] px-5 py-2.5 text-sm font-semibold text-[#11100d] transition hover:bg-[#f0be74]"
          >
            Go to For you
          </Link>
        </section>
      ) : (
        <ul className="mt-7 divide-y divide-white/10 border-t border-white/10">
          {items.map((item) => {
            const metaText = [item.year, formatLanguage(item.language)]
              .filter(Boolean)
              .join(" · ");
            return (
              <li
                key={item.tmdb_id}
                className="flex items-center justify-between gap-4 py-4"
              >
                <Link
                  to={`/film/${item.tmdb_id}`}
                  className="flex min-w-0 items-center gap-4 group"
                >
                  <HiddenRowThumb item={item} />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-[#f4f1ea] transition group-hover:text-[#e6b061] sm:text-base">
                      {item.title}
                    </p>
                    {metaText && (
                      <p className="truncate text-xs text-[#9e978b]">
                        {metaText}
                      </p>
                    )}
                  </div>
                </Link>

                <button
                  type="button"
                  onClick={() => handleUndo(item.tmdb_id)}
                  className="shrink-0 rounded-full border border-white/20 px-4 py-1.5 text-xs font-medium text-[#f4f1ea] transition hover:border-[#e6b061] hover:text-[#e6b061]"
                >
                  Undo
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </main>
  );
}
