import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import FilmCard, { pickFallbackGradient } from "../components/FilmCard";
import {
  formatLanguage,
  getPopular,
  searchFilms,
} from "../lib/api";

function SuggestionThumb({ item }) {
  const [failed, setFailed] = useState(false);
  const hasPoster = Boolean(item.poster_url) && !failed;
  return (
    <div className="h-12 w-8 shrink-0 overflow-hidden rounded-md border border-white/10 bg-[#1a1815]">
      {hasPoster ? (
        <img
          src={item.poster_url}
          alt=""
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

export default function SearchPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const urlQuery = searchParams.get("q") || "";
  const urlLang = searchParams.get("language") || "";
  const urlGenre = searchParams.get("genre") || "";
  const urlExact = searchParams.get("exact") === "true";

  const [inputValue, setInputValue] = useState(urlQuery);
  const [suggestions, setSuggestions] = useState([]);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [popular, setPopular] = useState([]);
  const [resultData, setResultData] = useState(null);
  const [loadingResults, setLoadingResults] = useState(false);
  const [error, setError] = useState("");

  const boxRef = useRef(null);

  useEffect(() => {
    setInputValue(urlQuery);
  }, [urlQuery]);

  // Load popular films once
  useEffect(() => {
    const controller = new AbortController();
    getPopular(12, controller.signal)
      .then((popJson) => {
        setPopular(popJson.results || []);
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);

  // Close dropdown when clicking outside
  useEffect(() => {
    function handleOutside(e) {
      if (boxRef.current && !boxRef.current.contains(e.target)) {
        setDropdownOpen(false);
        setActiveIndex(-1);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  // Debounced live suggestions (250 ms)
  useEffect(() => {
    const trimmed = inputValue.trim();
    if (!trimmed) {
      setSuggestions([]);
      setActiveIndex(-1);
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(() => {
      searchFilms({ q: trimmed, limit: 6, dropdown: true }, controller.signal)
        .then((json) => {
          setSuggestions(json.results || []);
          setActiveIndex(-1);
        })
        .catch(() => {});
    }, 250);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [inputValue]);

  // Fetch full results when URL query/filters change
  useEffect(() => {
    const trimmed = urlQuery.trim();
    if (!trimmed) {
      setResultData(null);
      setError("");
      setLoadingResults(false);
      return;
    }

    const controller = new AbortController();
    setLoadingResults(true);
    setError("");

    searchFilms(
      {
        q: trimmed,
        limit: 30,
        language: urlLang,
        genre: urlGenre,
        exact: urlExact,
      },
      controller.signal
    )
      .then((json) => setResultData(json))
      .catch((err) => {
        if (err.name === "AbortError") return;
        setError(err.message || "Search failed.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingResults(false);
      });

    return () => controller.abort();
  }, [urlQuery, urlLang, urlGenre, urlExact]);

  function submitSearch(rawQuery, opts = {}) {
    const q = (rawQuery ?? inputValue).trim();
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    const nextLang = opts.language !== undefined ? opts.language : urlLang;
    const nextGenre = opts.genre !== undefined ? opts.genre : urlGenre;
    if (nextLang) params.set("language", nextLang);
    if (nextGenre) params.set("genre", nextGenre);
    if (opts.exact) params.set("exact", "true");
    setDropdownOpen(false);
    setActiveIndex(-1);
    setSearchParams(params);
  }

  function handleKeyDown(e) {
    const totalRows = suggestions.length + 1; // +1 for "See all results"
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!dropdownOpen && inputValue.trim()) setDropdownOpen(true);
      setActiveIndex((prev) => (prev + 1) % totalRows);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) => (prev <= 0 ? totalRows - 1 : prev - 1));
    } else if (e.key === "Escape") {
      setDropdownOpen(false);
      setActiveIndex(-1);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (dropdownOpen && activeIndex >= 0 && activeIndex < suggestions.length) {
        const chosen = suggestions[activeIndex];
        setDropdownOpen(false);
        navigate(`/film/${chosen.tmdb_id}`);
      } else {
        submitSearch(inputValue);
      }
    }
  }

  function toggleLanguage(code) {
    const next = urlLang === code ? "" : code;
    submitSearch(urlQuery || inputValue, { language: next });
  }

  function toggleGenre(name) {
    const next = urlGenre === name ? "" : name;
    submitSearch(urlQuery || inputValue, { genre: next });
  }

  const trimmedUrlQuery = urlQuery.trim();
  const hasActiveFilters = Boolean(urlLang || urlGenre);
  const results = resultData?.results || [];
  const facetLangs = (resultData?.facets?.languages || []).filter(
    (l) => l.count > 0 || l.code === urlLang
  );
  const facetGenres = (resultData?.facets?.genres || []).filter(
    (g) => g.count > 0 || g.name === urlGenre
  );
  const topLangs = facetLangs.slice(0, 12);
  const topGenres = facetGenres.slice(0, 14);

  return (
    <main className="mx-auto min-h-[75vh] max-w-6xl overflow-x-hidden px-3.5 pt-16 sm:px-8 sm:pt-24">
      {/* Big search bar + live dropdown */}
      <div ref={boxRef} className="relative mx-auto max-w-2xl">
        <div className="flex items-center gap-3 rounded-full border border-white/18 bg-[#151310] px-5 py-3.5 shadow-xl transition focus-within:border-[#e6b061]/60">
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            className="shrink-0 text-[#9e978b]"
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
            value={inputValue}
            onFocus={() => {
              if (inputValue.trim()) setDropdownOpen(true);
            }}
            onChange={(e) => {
              setInputValue(e.target.value);
              setDropdownOpen(Boolean(e.target.value.trim()));
            }}
            onKeyDown={handleKeyDown}
            placeholder="Search films by title..."
            aria-label="Search films"
            className="w-full bg-transparent text-base text-[#f4f1ea] placeholder-[#7f796e] focus:outline-none sm:text-lg"
          />
          {inputValue && (
            <button
              type="button"
              onClick={() => {
                setInputValue("");
                setSuggestions([]);
                setDropdownOpen(false);
                setSearchParams({});
              }}
              aria-label="Clear search"
              className="rounded-full px-2 py-0.5 text-xs text-[#9e978b] hover:bg-white/5 hover:text-[#f4f1ea]"
            >
              Clear
            </button>
          )}
        </div>

        {/* Live suggestions dropdown (scrollable list, pinned "See all results" footer) */}
        {dropdownOpen && inputValue.trim() && (
          <div className="absolute inset-x-0 top-full z-30 mt-2 flex max-h-[calc(100vh-140px)] flex-col overflow-hidden rounded-2xl border border-white/14 bg-[#161411]/98 shadow-2xl backdrop-blur-xl">
            <div className="min-h-0 flex-1 overflow-y-auto">
              {suggestions.length > 0 ? (
                <ul>
                  {suggestions.map((item, idx) => (
                    <li key={item.tmdb_id}>
                      <Link
                        to={`/film/${item.tmdb_id}`}
                        onClick={() => setDropdownOpen(false)}
                        onMouseEnter={() => setActiveIndex(idx)}
                        className={`flex items-center gap-3.5 px-4 py-2.5 transition ${
                          activeIndex === idx ? "bg-white/10" : "hover:bg-white/5"
                        }`}
                      >
                        <SuggestionThumb item={item} />
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-[#f4f1ea]">
                            {item.title}
                          </p>
                          <p className="truncate text-xs text-[#9e978b]">
                            {[item.year, formatLanguage(item.language)]
                              .filter(Boolean)
                              .join(" · ")}
                          </p>
                        </div>
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="px-4 py-3 text-xs text-[#9e978b]">
                  No quick matches for “{inputValue.trim()}”.
                </p>
              )}
            </div>

            <button
              type="button"
              onClick={() => submitSearch(inputValue)}
              onMouseEnter={() => setActiveIndex(suggestions.length)}
              className={`flex w-full shrink-0 items-center justify-between border-t border-white/10 bg-[#161411] px-4 py-3 text-left text-xs font-medium text-[#e6b061] transition ${
                activeIndex === suggestions.length
                  ? "bg-white/10"
                  : "hover:bg-white/5"
              }`}
            >
              <span>See all results for “{inputValue.trim()}”</span>
              <span aria-hidden="true">↵</span>
            </button>
          </div>
        )}
      </div>

      {/* Filter chips (counts reflect current search results only, wrapped cleanly) */}
      {trimmedUrlQuery && (topLangs.length > 0 || topGenres.length > 0) && (
        <section className="mt-8 space-y-3">
          {topLangs.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] uppercase tracking-wider text-[#8f887c]">
                Language
              </span>
              {topLangs.map((l) => (
                <button
                  key={l.code}
                  type="button"
                  onClick={() => toggleLanguage(l.code)}
                  className={`rounded-full border px-3 py-1 text-xs transition ${
                    urlLang === l.code
                      ? "border-[#e6b061] bg-[#e6b061] font-medium text-[#11100d]"
                      : "border-white/15 bg-white/[0.03] text-[#d6cfc2] hover:border-white/35"
                  }`}
                >
                  {formatLanguage(l.code)}{" "}
                  <span className="opacity-60">({l.count})</span>
                </button>
              ))}
            </div>
          )}

          {topGenres.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] uppercase tracking-wider text-[#8f887c]">
                Genre
              </span>
              {topGenres.map((g) => (
                <button
                  key={g.name}
                  type="button"
                  onClick={() => toggleGenre(g.name)}
                  className={`rounded-full border px-3 py-1 text-xs transition ${
                    urlGenre === g.name
                      ? "border-[#e6b061] bg-[#e6b061] font-medium text-[#11100d]"
                      : "border-white/15 bg-white/[0.03] text-[#d6cfc2] hover:border-white/35"
                  }`}
                >
                  {g.name} <span className="opacity-60">({g.count})</span>
                </button>
              ))}
              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={() =>
                    submitSearch(urlQuery, { language: "", genre: "" })
                  }
                  className="rounded-full px-3 py-1 text-xs text-[#e6b061] hover:underline"
                >
                  Clear filters
                </button>
              )}
            </div>
          )}
        </section>
      )}

      {/* Typo correction note */}
      {trimmedUrlQuery && resultData?.did_you_mean && (
        <p className="mt-5 text-sm text-[#b9b2a5]">
          Showing results for{" "}
          <span className="font-medium text-[#f4f1ea]">
            {resultData.did_you_mean}
          </span>
          .{" "}
          <button
            type="button"
            onClick={() => submitSearch(urlQuery, { exact: true })}
            className="text-[#e6b061] underline underline-offset-2 hover:text-[#f0be74]"
          >
            Search for “{trimmedUrlQuery}” instead
          </button>
          .
        </p>
      )}

      {/* Results / Loading / Empty / Popular */}
      {!trimmedUrlQuery ? (
        <section className="mt-12">
          <h1 className="font-display text-3xl text-[#f4f1ea] sm:text-4xl">
            Popular right now
          </h1>
          <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 lg:gap-5">
            {popular.map((item) => (
              <FilmCard key={item.tmdb_id} item={item} />
            ))}
          </div>
        </section>
      ) : loadingResults ? (
        <div className="mt-10 grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <div
              key={i}
              className="aspect-[2/3] animate-pulse rounded-xl bg-white/8"
            />
          ))}
        </div>
      ) : error ? (
        <p className="mt-10 text-sm text-[#e6b061]">{error}</p>
      ) : results.length > 0 ? (
        <section className="mt-8">
          <h1 className="font-display text-3xl text-[#f4f1ea] sm:text-4xl">
            Results for “{trimmedUrlQuery}”
            <span className="ml-3 font-sans text-sm font-normal text-[#8f887c]">
              {resultData.total} {resultData.total === 1 ? "film" : "films"}
            </span>
          </h1>
          <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 lg:gap-5">
            {results.map((item) => (
              <FilmCard key={item.tmdb_id} item={item} />
            ))}
          </div>
        </section>
      ) : (
        <section className="mt-12">
          <h1 className="font-display text-4xl text-[#f4f1ea]">
            No matches for “{trimmedUrlQuery}”
          </h1>
          <p className="mt-2 text-sm text-[#9e978b]">
            Try another spelling, clear a filter, or explore popular films below.
          </p>
          {popular.length > 0 && (
            <>
              <h2 className="font-display mt-10 text-2xl text-[#f4f1ea] sm:text-3xl">
                Popular right now
              </h2>
              <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 lg:gap-5">
                {popular.slice(0, 6).map((item) => (
                  <FilmCard key={item.tmdb_id} item={item} />
                ))}
              </div>
            </>
          )}
        </section>
      )}
    </main>
  );
}
