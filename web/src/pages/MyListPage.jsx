import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { pickFallbackGradient } from "../components/FilmCard";
import { useAuth } from "../context/AuthContext";
import {
  deleteMyFeedback,
  formatLanguage,
  getMyFeedback,
  putMyFeedback,
} from "../lib/api";

const PAGE_SIZE = 48;

function MyListCard({ item, tab, onRemove }) {
  const [imgFailed, setImgFailed] = useState(false);
  const hasPoster = Boolean(item.poster_url) && !imgFailed;
  const metaText = [item.year, formatLanguage(item.language)]
    .filter(Boolean)
    .join(" · ");

  return (
    <div className="group relative">
      <Link to={`/film/${item.tmdb_id}`} className="block">
        <div className="relative aspect-[2/3] w-full overflow-hidden rounded-xl border border-white/10 bg-[#171512] shadow-lg transition group-hover:border-[#e6b061]/45">
          {hasPoster ? (
            <img
              src={item.poster_url}
              alt={item.title}
              loading="lazy"
              onError={() => setImgFailed(true)}
              className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
            />
          ) : (
            <>
              <div
                className={`h-full w-full bg-gradient-to-b ${pickFallbackGradient(item.tmdb_id)}`}
              />
              <div className="pointer-events-none absolute inset-x-0 bottom-0 h-2/5 bg-gradient-to-t from-black/90 to-transparent" />
              <p className="absolute inset-x-0 bottom-0 p-2.5 text-xs font-semibold text-[#f4f1ea]">
                {item.title}
              </p>
            </>
          )}

          {/* Amber heart badge on liked films */}
          {tab === "liked" && (
            <span
              aria-hidden="true"
              className="absolute left-2 top-2 flex h-7 w-7 items-center justify-center rounded-full bg-black/70 text-[#e6b061] backdrop-blur-sm"
            >
              <svg width="14" height="13" viewBox="0 0 24 22" fill="currentColor">
                <path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z" />
              </svg>
            </span>
          )}
        </div>
      </Link>

      {/* Remove button: always visible on phone, on hover on desktop */}
      <button
        type="button"
        onClick={() => onRemove(item)}
        className="absolute right-2 top-2 rounded-full border border-white/25 bg-black/80 px-2.5 py-1 text-[11px] font-medium text-[#f4f1ea] backdrop-blur-sm transition hover:border-[#e6b061] hover:text-[#e6b061] sm:opacity-0 sm:group-hover:opacity-100 sm:focus:opacity-100"
      >
        Remove
      </button>

      <Link to={`/film/${item.tmdb_id}`} className="mt-2 block space-y-0.5">
        <p className="line-clamp-2 text-sm font-medium leading-snug text-[#f4f1ea] transition group-hover:text-[#e6b061]">
          {item.title}
        </p>
        {metaText && (
          <p className="truncate text-[11px] text-[#8f887c]">{metaText}</p>
        )}
      </Link>
    </div>
  );
}

export default function MyListPage() {
  const navigate = useNavigate();
  const { session, user, authLoading, refreshFeedback } = useAuth();

  const [tab, setTab] = useState("liked");
  const [sort, setSort] = useState("recent");
  const [data, setData] = useState({
    liked: [],
    disliked: [],
    counts: { liked: 0, disliked: 0, not_interested: 0 },
    has_more: { liked: false, disliked: false },
  });
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const [undoItem, setUndoItem] = useState(null);
  const undoTimerRef = useRef(null);

  useEffect(() => {
    if (!authLoading && !user) {
      navigate("/signin?next=/my-list", { replace: true });
    }
  }, [authLoading, user, navigate]);

  const loadList = useCallback(
    async (signal) => {
      if (!session?.access_token) return;
      setLoading(true);
      setError("");
      try {
        const json = await getMyFeedback(
          session.access_token,
          { sort, offset: 0, limit: PAGE_SIZE },
          signal
        );
        setData(json);
      } catch (err) {
        if (err.name === "AbortError") return;
        setError(err.message || "Could not load your list.");
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [session?.access_token, sort]
  );

  useEffect(() => {
    if (!session?.access_token) return;
    const controller = new AbortController();
    loadList(controller.signal);
    return () => controller.abort();
  }, [session?.access_token, loadList]);

  useEffect(() => {
    return () => {
      if (undoTimerRef.current) clearTimeout(undoTimerRef.current);
    };
  }, []);

  async function handleRemove(item) {
    if (!session?.access_token) return;
    const bucketKey = item.status === "dislike" ? "disliked" : "liked";

    // Optimistic removal
    setData((prev) => ({
      ...prev,
      [bucketKey]: prev[bucketKey].filter((x) => x.tmdb_id !== item.tmdb_id),
      counts: {
        ...prev.counts,
        [bucketKey]: Math.max(0, (prev.counts?.[bucketKey] || 0) - 1),
      },
    }));

    setUndoItem(item);
    if (undoTimerRef.current) clearTimeout(undoTimerRef.current);
    undoTimerRef.current = setTimeout(() => setUndoItem(null), 6000);

    try {
      await deleteMyFeedback(session.access_token, item.tmdb_id);
      refreshFeedback();
    } catch (err) {
      setError(err.message || "Could not remove film.");
      loadList();
    }
  }

  async function handleUndo() {
    if (!undoItem || !session?.access_token) return;
    const restoring = undoItem;
    setUndoItem(null);
    if (undoTimerRef.current) clearTimeout(undoTimerRef.current);
    try {
      await putMyFeedback(session.access_token, restoring.tmdb_id, restoring.status);
      await Promise.all([loadList(), refreshFeedback()]);
    } catch (err) {
      setError(err.message || "Could not restore film.");
    }
  }

  async function handleLoadMore() {
    if (!session?.access_token || loadingMore) return;
    const currentLen = (data[tab] || []).length;
    setLoadingMore(true);
    try {
      const json = await getMyFeedback(session.access_token, {
        sort,
        offset: currentLen,
        limit: PAGE_SIZE,
      });
      setData((prev) => {
        const seen = new Set(prev[tab].map((x) => x.tmdb_id));
        const fresh = (json[tab] || []).filter((x) => !seen.has(x.tmdb_id));
        return {
          ...prev,
          [tab]: [...prev[tab], ...fresh],
          counts: json.counts,
          has_more: json.has_more,
        };
      });
    } catch (err) {
      setError(err.message || "Could not load more films.");
    } finally {
      setLoadingMore(false);
    }
  }

  if (authLoading || !user) {
    return (
      <main className="mx-auto min-h-[75vh] max-w-6xl px-3.5 pt-24 sm:px-8">
        <div className="h-12 w-40 animate-pulse rounded-xl bg-white/8" />
      </main>
    );
  }

  const activeItems = data[tab] || [];
  const likedCount = data.counts?.liked ?? data.liked.length;
  const dislikedCount = data.counts?.disliked ?? data.disliked.length;
  const hasMore = Boolean(data.has_more?.[tab]);

  return (
    <main className="mx-auto min-h-[75vh] max-w-6xl overflow-x-hidden px-3.5 pt-20 sm:px-8 sm:pt-24">
      <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-display text-5xl leading-none text-[#f4f1ea] sm:text-6xl">
            My list
          </h1>
          <p className="mt-2 text-sm text-[#9e978b]">
            Films you’ve liked and disliked. They shape what we recommend.
          </p>
        </div>

        <label className="inline-flex items-center rounded-full border border-white/18 bg-[#161411] px-4 py-2 text-xs text-[#d6cfc2] transition hover:border-white/35">
          <span className="mr-1.5 text-[#8f887c]">Sort:</span>
          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            aria-label="Sort my list"
            className="cursor-pointer bg-transparent pr-1 font-medium text-[#f4f1ea] focus:outline-none"
          >
            <option value="recent" className="bg-[#161411]">
              Recently added
            </option>
            <option value="title" className="bg-[#161411]">
              Title
            </option>
          </select>
        </label>
      </div>

      {/* Tabs */}
      <div className="mt-6 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setTab("liked")}
          className={`rounded-full border px-4 py-1.5 text-xs font-medium transition ${
            tab === "liked"
              ? "border-[#e6b061] bg-[#e6b061] text-[#11100d]"
              : "border-white/15 bg-white/[0.03] text-[#d6cfc2] hover:border-white/35"
          }`}
        >
          Liked · {likedCount}
        </button>
        <button
          type="button"
          onClick={() => setTab("disliked")}
          className={`rounded-full border px-4 py-1.5 text-xs font-medium transition ${
            tab === "disliked"
              ? "border-[#e6b061] bg-[#e6b061] text-[#11100d]"
              : "border-white/15 bg-white/[0.03] text-[#d6cfc2] hover:border-white/35"
          }`}
        >
          Disliked · {dislikedCount}
        </button>
      </div>

      {error && <p className="mt-6 text-sm text-[#f0a470]">{error}</p>}

      {loading ? (
        <div className="mt-8 grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <div
              key={i}
              className="aspect-[2/3] animate-pulse rounded-xl bg-white/8"
            />
          ))}
        </div>
      ) : activeItems.length === 0 ? (
        <section className="mt-14 flex flex-col items-start">
          <h2 className="font-display text-4xl text-[#f4f1ea]">
            {tab === "liked" ? "No liked films yet" : "No disliked films"}
          </h2>
          <p className="mt-2 max-w-md text-sm text-[#9e978b]">
            {tab === "liked"
              ? "Pick a few favourites or browse the catalog to start shaping your recommendations."
              : "Films you dislike won’t show up in your For you rows."}
          </p>
          <div className="mt-5 flex flex-wrap gap-2.5">
            <Link
              to={tab === "liked" ? "/onboarding" : "/browse"}
              className="rounded-full bg-[#e6b061] px-5 py-2.5 text-sm font-semibold text-[#11100d] transition hover:bg-[#f0be74]"
            >
              {tab === "liked" ? "Pick your favourites" : "Browse films"}
            </Link>
            {tab === "liked" && (
              <Link
                to="/browse"
                className="rounded-full border border-white/18 px-5 py-2.5 text-sm font-medium text-[#f4f1ea] transition hover:border-white/40"
              >
                Browse films
              </Link>
            )}
          </div>
        </section>
      ) : (
        <>
          <section className="mt-7 grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 lg:gap-5">
            {activeItems.map((item) => (
              <MyListCard
                key={item.tmdb_id}
                item={item}
                tab={tab}
                onRemove={handleRemove}
              />
            ))}
          </section>

          {hasMore && (
            <div className="mt-10 flex justify-center">
              <button
                type="button"
                onClick={handleLoadMore}
                disabled={loadingMore}
                className="rounded-full border border-white/20 bg-[#161411] px-7 py-2.5 text-sm font-medium text-[#f4f1ea] transition hover:border-[#e6b061]/60 hover:text-[#e6b061] disabled:opacity-50"
              >
                {loadingMore ? "Loading…" : "Load more"}
              </button>
            </div>
          )}
        </>
      )}

      {/* Undo toast */}
      {undoItem && (
        <div className="fixed inset-x-0 bottom-5 z-50 flex justify-center px-4">
          <div className="flex items-center gap-3 rounded-full border border-white/15 bg-[#191714]/95 px-4 py-2.5 text-xs text-[#f4f1ea] shadow-2xl backdrop-blur-md">
            <span className="truncate max-w-[200px] sm:max-w-xs">
              Removed {undoItem.title}.
            </span>
            <button
              type="button"
              onClick={handleUndo}
              className="shrink-0 font-semibold text-[#e6b061] hover:underline"
            >
              Undo
            </button>
          </div>
        </div>
      )}
    </main>
  );
}
