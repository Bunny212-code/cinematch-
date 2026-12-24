import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import FilmCard, { pickFallbackGradient } from "../components/FilmCard";
import { useAuth } from "../context/AuthContext";
import { formatLanguage, getForYouPopular, getMyForYou } from "../lib/api";

function TopPickHero({ item, onAction, busy }) {
  const [posterFailed, setPosterFailed] = useState(false);
  const [backdropFailed, setBackdropFailed] = useState(false);

  useEffect(() => {
    setPosterFailed(false);
    setBackdropFailed(false);
  }, [item.tmdb_id]);

  const hasPoster = Boolean(item.poster_url) && !posterFailed;
  const hasBackdrop = Boolean(item.backdrop_url) && !backdropFailed;
  const metaText = [item.year, formatLanguage(item.language)]
    .filter(Boolean)
    .join(" · ");

  return (
    <section className="relative overflow-hidden rounded-3xl border border-white/12 bg-[#14171a] shadow-2xl">
      {/* Subtle backdrop tint */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        {hasBackdrop ? (
          <img
            src={item.backdrop_url}
            alt=""
            onError={() => setBackdropFailed(true)}
            className="h-full w-full object-cover opacity-30"
          />
        ) : (
          <div className="h-full w-full bg-gradient-to-br from-[#173041] via-[#121c22] to-[#0e0d0b]" />
        )}
        <div className="absolute inset-0 bg-gradient-to-r from-[#0e0d0b]/85 via-[#0e0d0b]/70 to-[#0e0d0b]/90" />
      </div>

      <div className="relative z-10 flex flex-col gap-5 p-5 sm:flex-row sm:items-center sm:gap-8 sm:p-8">
        <Link
          to={`/film/${item.tmdb_id}`}
          className="relative mx-auto aspect-[2/3] w-36 shrink-0 overflow-hidden rounded-2xl border border-white/12 bg-[#171512] shadow-xl sm:mx-0 sm:w-44"
        >
          {hasPoster ? (
            <img
              src={item.poster_url}
              alt={item.title}
              onError={() => setPosterFailed(true)}
              className="h-full w-full object-cover"
            />
          ) : (
            <>
              <div
                className={`h-full w-full bg-gradient-to-b ${pickFallbackGradient(item.tmdb_id)}`}
              />
              <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-black/85 to-transparent" />
              <p className="absolute inset-x-0 bottom-0 p-3 text-xs font-semibold text-[#f4f1ea]">
                {item.title}
              </p>
            </>
          )}
        </Link>

        <div className="min-w-0 flex-1">
          <span className="inline-block rounded-full border border-white/18 bg-black/35 px-3 py-1 text-[10px] font-medium uppercase tracking-[0.16em] text-[#c7c0b3]">
            Top pick for you
          </span>

          <Link to={`/film/${item.tmdb_id}`} className="block">
            <h2 className="font-display mt-3 break-words text-4xl leading-[1.02] text-[#f4f1ea] transition hover:text-[#e6b061] sm:text-5xl">
              {item.title}
            </h2>
          </Link>

          <p className="mt-2 text-xs text-[#9e978b] sm:text-sm">
            {metaText}
            {metaText && item.because_title ? " · " : ""}
            {item.because_title && (
              <span className="text-[#c7c0b3]">
                Because you liked {item.because_title}
              </span>
            )}
          </p>

          {item.reason && (
            <p className="mt-2 text-xs text-[#9e978b]">{item.reason}</p>
          )}

          <div className="mt-5 flex flex-col gap-2.5 sm:flex-row sm:items-center">
            <button
              type="button"
              disabled={busy}
              onClick={() => onAction(item.tmdb_id, "like")}
              className="w-full rounded-full bg-[#e6b061] px-6 py-2.5 text-sm font-semibold text-[#11100d] transition hover:bg-[#f0be74] disabled:opacity-60 sm:w-auto"
            >
              Like
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => onAction(item.tmdb_id, "not_interested")}
              className="w-full rounded-full border border-white/20 bg-transparent px-5 py-2.5 text-sm font-medium text-[#f4f1ea] transition hover:border-white/45 hover:bg-white/5 disabled:opacity-60 sm:w-auto"
            >
              Not interested
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}

export default function ForYouPage() {
  const { session, user, authLoading, toggleFilmFeedback } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionBusy, setActionBusy] = useState(false);
  const [error, setError] = useState("");

  const fetchForYou = useCallback(
    async (signal) => {
      setError("");
      try {
        const json = session?.access_token
          ? await getMyForYou(session.access_token, signal)
          : await getForYouPopular(signal);
        setData(json);
      } catch (err) {
        if (err.name === "AbortError") return;
        setError(err.message || "Could not load your recommendations.");
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [session?.access_token]
  );

  useEffect(() => {
    if (authLoading) return;
    const controller = new AbortController();
    setLoading(true);
    fetchForYou(controller.signal);
    return () => controller.abort();
  }, [authLoading, fetchForYou]);

  async function handleTopPickAction(tmdbId, status) {
    if (!session?.access_token || actionBusy) return;
    setActionBusy(true);
    setError("");
    try {
      await toggleFilmFeedback(tmdbId, status);
      await fetchForYou();
    } catch (err) {
      setError(err.message || "Could not save your choice.");
    } finally {
      setActionBusy(false);
    }
  }

  const topPick = data?.top_pick || null;
  const rows = data?.rows || [];
  const showPersonalizeBanner = Boolean(data?.needs_onboarding);

  return (
    <main className="mx-auto min-h-[75vh] max-w-6xl overflow-x-hidden px-3.5 pt-20 sm:px-8 sm:pt-24">
      <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-display text-5xl leading-none text-[#f4f1ea] sm:text-6xl">
            For you
          </h1>
          <p className="mt-2 text-sm text-[#9e978b]">
            {showPersonalizeBanner
              ? data?.message || "Pick a few films you love to personalise this page"
              : "Picked from the films you like."}
          </p>
        </div>

        {showPersonalizeBanner && (
          <Link
            to={user ? "/onboarding" : "/signin?next=/onboarding"}
            className="shrink-0 rounded-full bg-[#e6b061] px-5 py-2.5 text-sm font-semibold text-[#11100d] transition hover:bg-[#f0be74]"
          >
            Pick your favourites
          </Link>
        )}
      </div>

      {error && <p className="mt-6 text-sm text-[#f0a470]">{error}</p>}

      {loading ? (
        <div className="mt-8 space-y-10">
          <div className="h-64 animate-pulse rounded-3xl bg-white/8" />
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-6">
            {Array.from({ length: 6 }).map((_, i) => (
              <div
                key={i}
                className="aspect-[2/3] animate-pulse rounded-xl bg-white/8"
              />
            ))}
          </div>
        </div>
      ) : !topPick && rows.length === 0 ? (
        <section className="mt-16 flex flex-col items-start">
          <h2 className="font-display text-4xl text-[#f4f1ea]">
            You’re all caught up
          </h2>
          <p className="mt-2 max-w-md text-sm text-[#9e978b]">
            {data?.message ||
              "Explore the full catalog in Browse to find something new."}
          </p>
          <Link
            to="/browse"
            className="mt-5 rounded-full bg-[#e6b061] px-5 py-2.5 text-sm font-semibold text-[#11100d] transition hover:bg-[#f0be74]"
          >
            Browse films
          </Link>
        </section>
      ) : (
        <div className="mt-7 space-y-12">
          {topPick && (
            <TopPickHero
              item={topPick}
              onAction={handleTopPickAction}
              busy={actionBusy}
            />
          )}

          {rows.map((row) => (
            <section key={row.title}>
              <h2 className="font-display text-2xl text-[#f4f1ea] sm:text-3xl">
                {row.title}
              </h2>
              <div className="relative mt-4">
                <div className="no-scrollbar flex gap-3.5 overflow-x-auto pb-2 pr-8 sm:gap-4 sm:pr-12">
                  {row.items.map((item) => (
                    <div
                      key={item.tmdb_id}
                      className="w-[140px] shrink-0 sm:w-[162px] lg:w-[172px]"
                    >
                      <FilmCard item={item} />
                    </div>
                  ))}
                </div>
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-y-0 right-0 w-12 bg-gradient-to-l from-[#0e0d0b] to-transparent sm:w-20"
                />
              </div>
            </section>
          ))}
        </div>
      )}
    </main>
  );
}
