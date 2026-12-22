import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import FilmCard from "../components/FilmCard";
import {
  browseFilms,
  formatLanguage,
  getFilterMetaFiltered,
} from "../lib/api";

const PAGE_SIZE = 24;
const QUICK_LANGS = ["en", "te", "hi", "ta", "ko", "ja"];

const SORT_LABELS = {
  popular: "Popular",
  rating: "Rating",
  newest: "Newest",
};

function labelCase(code) {
  const upper = formatLanguage(code);
  return upper ? upper.charAt(0) + upper.slice(1).toLowerCase() : code;
}

export default function BrowsePage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const urlLang = searchParams.get("language") || "";
  const urlGenre = searchParams.get("genre") || "";
  const urlSort = SORT_LABELS[searchParams.get("sort")]
    ? searchParams.get("sort")
    : "popular";
  const urlFamily = searchParams.get("family_friendly") === "true";

  const [meta, setMeta] = useState({ languages: [], genres: [] });
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");

  // Load filter options whenever family filter changes
  useEffect(() => {
    const controller = new AbortController();
    getFilterMetaFiltered({ familyFriendly: urlFamily }, controller.signal)
      .then((json) => setMeta(json))
      .catch(() => {});
    return () => controller.abort();
  }, [urlFamily]);

  // Reset and fetch page 1 when URL filters/sort change
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    window.scrollTo({ top: 0, behavior: "instant" });

    browseFilms(
      {
        language: urlLang,
        genre: urlGenre,
        familyFriendly: urlFamily,
        sort: urlSort,
        offset: 0,
        limit: PAGE_SIZE,
      },
      controller.signal
    )
      .then((json) => {
        setItems(json.items || []);
        setTotal(json.total || 0);
        setHasMore(Boolean(json.has_more));
      })
      .catch((err) => {
        if (err.name === "AbortError") return;
        setError(err.message || "Could not load films.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [urlLang, urlGenre, urlFamily, urlSort]);

  function updateParams(patch) {
    const next = new URLSearchParams();
    const lang = patch.language !== undefined ? patch.language : urlLang;
    const genre = patch.genre !== undefined ? patch.genre : urlGenre;
    const sort = patch.sort !== undefined ? patch.sort : urlSort;
    const family =
      patch.family_friendly !== undefined ? patch.family_friendly : urlFamily;

    if (lang) next.set("language", lang);
    if (genre) next.set("genre", genre);
    if (sort && sort !== "popular") next.set("sort", sort);
    if (family) next.set("family_friendly", "true");
    setSearchParams(next);
  }

  function handleLoadMore() {
    if (loadingMore || !hasMore) return;
    setLoadingMore(true);
    browseFilms({
      language: urlLang,
      genre: urlGenre,
      familyFriendly: urlFamily,
      sort: urlSort,
      offset: items.length,
      limit: PAGE_SIZE,
    })
      .then((json) => {
        setItems((prev) => {
          const seen = new Set(prev.map((x) => x.tmdb_id));
          const fresh = (json.items || []).filter((x) => !seen.has(x.tmdb_id));
          return [...prev, ...fresh];
        });
        setTotal(json.total || 0);
        setHasMore(Boolean(json.has_more));
      })
      .catch((err) => setError(err.message || "Could not load more films."))
      .finally(() => setLoadingMore(false));
  }

  const extraLangs = meta.languages.filter(
    (l) => !QUICK_LANGS.includes(l.code)
  );
  const selectedIsExtra = Boolean(urlLang) && !QUICK_LANGS.includes(urlLang);

  return (
    <main className="mx-auto min-h-[75vh] max-w-6xl overflow-x-hidden px-3.5 pt-16 sm:px-8 sm:pt-24">
      {/* Heading + Sort */}
      <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-display text-5xl leading-none text-[#f4f1ea] sm:text-6xl">
            Browse films
          </h1>
          <p className="mt-2 text-sm text-[#9e978b]">
            {loading
              ? "Loading…"
              : `${total.toLocaleString()} ${total === 1 ? "film" : "films"}`}
          </p>
        </div>

        {/* Sort pill */}
        <label className="relative inline-flex items-center rounded-full border border-white/18 bg-[#161411] px-4 py-2 text-xs text-[#d6cfc2] transition hover:border-white/35">
          <span className="mr-1.5 text-[#8f887c]">Sort:</span>
          <select
            value={urlSort}
            onChange={(e) => updateParams({ sort: e.target.value })}
            aria-label="Sort films"
            className="cursor-pointer bg-transparent pr-1 font-medium text-[#f4f1ea] focus:outline-none"
          >
            <option value="popular" className="bg-[#161411]">
              Popular
            </option>
            <option value="rating" className="bg-[#161411]">
              Rating
            </option>
            <option value="newest" className="bg-[#161411]">
              Newest
            </option>
          </select>
        </label>
      </div>

      {/* Filter bar */}
      <section className="mt-6 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => updateParams({ language: "" })}
          className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
            !urlLang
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
            onClick={() =>
              updateParams({ language: urlLang === code ? "" : code })
            }
            className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
              urlLang === code
                ? "border-[#e6b061] bg-[#e6b061] text-[#11100d]"
                : "border-white/15 bg-white/[0.03] text-[#d6cfc2] hover:border-white/35"
            }`}
          >
            {labelCase(code)}
          </button>
        ))}

        {/* More languages dropdown (includes Marathi, Malayalam, etc.) */}
        {extraLangs.length > 0 && (
          <select
            value={selectedIsExtra ? urlLang : ""}
            onChange={(e) => updateParams({ language: e.target.value })}
            aria-label="More languages"
            className={`max-w-full cursor-pointer rounded-full border px-3.5 py-1.5 text-xs font-medium transition focus:outline-none ${
              selectedIsExtra
                ? "border-[#e6b061] bg-[#e6b061] text-[#11100d]"
                : "border-white/15 bg-[#161411] text-[#d6cfc2] hover:border-white/35"
            }`}
          >
            <option value="" className="bg-[#161411] text-[#f4f1ea]">
              More languages
            </option>
            {extraLangs.map((l) => (
              <option
                key={l.code}
                value={l.code}
                className="bg-[#161411] text-[#f4f1ea]"
              >
                {labelCase(l.code)} ({l.count})
              </option>
            ))}
          </select>
        )}

        {/* Genre dropdown */}
        <select
          value={urlGenre}
          onChange={(e) => updateParams({ genre: e.target.value })}
          aria-label="Filter by genre"
          className={`max-w-full cursor-pointer rounded-full border px-3.5 py-1.5 text-xs font-medium transition focus:outline-none ${
            urlGenre
              ? "border-[#e6b061] bg-[#e6b061] text-[#11100d]"
              : "border-white/15 bg-[#161411] text-[#d6cfc2] hover:border-white/35"
          }`}
        >
          <option value="" className="bg-[#161411] text-[#f4f1ea]">
            Genre: All
          </option>
          {meta.genres.map((g) => (
            <option
              key={g.name}
              value={g.name}
              className="bg-[#161411] text-[#f4f1ea]"
            >
              {g.name} ({g.count})
            </option>
          ))}
        </select>

        {/* Family friendly toggle */}
        <button
          type="button"
          role="switch"
          aria-checked={urlFamily}
          onClick={() => updateParams({ family_friendly: !urlFamily })}
          className="ml-1 inline-flex items-center gap-2 rounded-full px-1 py-1 text-xs text-[#d6cfc2] transition hover:text-[#f4f1ea]"
        >
          <span
            className={`relative inline-flex h-5 w-9 items-center rounded-full border transition ${
              urlFamily
                ? "border-[#e6b061] bg-[#e6b061]"
                : "border-white/20 bg-white/10"
            }`}
          >
            <span
              className={`inline-block h-3.5 w-3.5 transform rounded-full transition ${
                urlFamily
                  ? "translate-x-4 bg-[#11100d]"
                  : "translate-x-0.5 bg-[#d6cfc2]"
              }`}
            />
          </span>
          <span>Family friendly</span>
        </button>
      </section>

      {/* Error */}
      {error && <p className="mt-8 text-sm text-[#e6b061]">{error}</p>}

      {/* Loading skeleton */}
      {loading ? (
        <div className="mt-8 grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {Array.from({ length: 10 }).map((_, i) => (
            <div
              key={i}
              className="aspect-[2/3] animate-pulse rounded-xl bg-white/8"
            />
          ))}
        </div>
      ) : items.length === 0 ? (
        /* Empty state */
        <section className="mt-16 flex flex-col items-start">
          <h2 className="font-display text-4xl text-[#f4f1ea]">
            No films match these filters
          </h2>
          <p className="mt-2 text-sm text-[#9e978b]">
            Try a different language or genre, or clear all filters to browse the full catalog.
          </p>
          <button
            type="button"
            onClick={() => setSearchParams({})}
            className="mt-5 rounded-full bg-[#e6b061] px-5 py-2.5 text-sm font-medium text-[#11100d] transition hover:bg-[#f0be74]"
          >
            Clear filters
          </button>
        </section>
      ) : (
        /* Staggered grid */
        <>
          <section className="mt-8 grid grid-cols-2 items-start gap-4 sm:grid-cols-3 sm:gap-5 md:grid-cols-4 lg:grid-cols-5">
            {items.map((item, idx) => (
              <div
                key={item.tmdb_id}
                className={idx % 5 === 1 || idx % 5 === 3 ? "lg:mt-6" : ""}
              >
                <FilmCard item={item} />
              </div>
            ))}
          </section>

          {hasMore && (
            <div className="mt-12 flex justify-center">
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
    </main>
  );
}
