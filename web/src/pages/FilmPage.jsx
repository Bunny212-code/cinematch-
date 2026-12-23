import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import FilmCard, { pickFallbackGradient } from "../components/FilmCard";
import { useAuth } from "../context/AuthContext";
import { formatLanguage, getFilm, getRecommendations } from "../lib/api";

function OtherVersionCard({ item }) {
  const [imgFailed, setImgFailed] = useState(false);
  const hasPoster = Boolean(item.poster_url) && !imgFailed;
  const subParts = [];
  if (item.language) subParts.push(formatLanguage(item.language));
  if (item.year) subParts.push(item.year);

  return (
    <Link
      to={`/film/${item.tmdb_id}`}
      className="flex items-center gap-3.5 rounded-xl border border-white/12 bg-[#14120f] p-2.5 transition hover:border-[#e6b061]/45 hover:bg-[#191612]"
    >
      <div className="h-14 w-10 shrink-0 overflow-hidden rounded-md border border-white/10 bg-[#1a1815]">
        {hasPoster ? (
          <img
            src={item.poster_url}
            alt={item.title}
            loading="lazy"
            onError={() => setImgFailed(true)}
            className="h-full w-full object-cover"
          />
        ) : (
          <div
            className={`h-full w-full bg-gradient-to-b ${pickFallbackGradient(item.tmdb_id)}`}
          />
        )}
      </div>
      <div className="min-w-0">
        <p className="truncate text-sm font-medium text-[#f4f1ea]">
          {item.title}
        </p>
        <p className="truncate text-xs text-[#9e978b]">
          {subParts.join(" · ") || "Related version"}
        </p>
      </div>
    </Link>
  );
}

export default function FilmPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user, feedbackById, toggleFilmFeedback } = useAuth();
  const [film, setFilm] = useState(null);
  const [recData, setRecData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [posterFailed, setPosterFailed] = useState(false);
  const [backdropFailed, setBackdropFailed] = useState(false);
  const [actionMsg, setActionMsg] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    setPosterFailed(false);
    setBackdropFailed(false);
    setActionMsg("");
    window.scrollTo({ top: 0, behavior: "instant" });

    Promise.all([
      getFilm(id, controller.signal),
      getRecommendations(id, 10, controller.signal),
    ])
      .then(([filmJson, recJson]) => {
        setFilm(filmJson);
        setRecData(recJson);
      })
      .catch((err) => {
        if (err.name === "AbortError") return;
        setError(err.message || "Something went wrong loading this film.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [id]);

  if (loading) {
    return (
      <main className="mx-auto min-h-[70vh] max-w-6xl px-5 pt-28 sm:px-8">
        <div className="grid gap-8 md:grid-cols-[260px_1fr]">
          <div className="aspect-[2/3] w-full max-w-[260px] animate-pulse rounded-2xl bg-white/8" />
          <div className="space-y-4 pt-4">
            <div className="h-6 w-52 animate-pulse rounded-full bg-white/8" />
            <div className="h-14 w-3/4 animate-pulse rounded-xl bg-white/8" />
            <div className="h-24 w-full animate-pulse rounded-xl bg-white/8" />
          </div>
        </div>
      </main>
    );
  }

  if (error || !film) {
    return (
      <main className="mx-auto flex min-h-[65vh] max-w-3xl flex-col items-start justify-center px-5 pt-24 sm:px-8">
        <h1 className="font-display text-5xl text-[#f4f1ea]">Film not found</h1>
        <p className="mt-3 text-sm text-[#9e978b]">{error}</p>
        <Link
          to="/film/157336"
          className="mt-6 rounded-full bg-[#e6b061] px-5 py-2.5 text-sm font-medium text-[#11100d] transition hover:bg-[#f0be74]"
        >
          Go to Interstellar
        </Link>
      </main>
    );
  }

  const hasPoster = Boolean(film.poster_url) && !posterFailed;
  const hasBackdrop = Boolean(film.backdrop_url) && !backdropFailed;
  const recs = recData?.recommendations || [];
  const otherVersions = recData?.other_versions || [];
  const sameFranchise = recData?.same_franchise || [];

  const metaParts = [];
  if (film.year) metaParts.push(String(film.year));
  if (film.language) metaParts.push(formatLanguage(film.language));
  if (film.runtime) metaParts.push(`${film.runtime} MIN`);
  if (film.rating) metaParts.push(`★ ${film.rating}`);

  const activeStatus = feedbackById[Number(id)] || null;

  async function handleAction(status) {
    if (!user) {
      navigate(`/signin?next=${encodeURIComponent(`/film/${id}`)}`);
      return;
    }
    setActionMsg("");
    try {
      await toggleFilmFeedback(Number(id), status);
    } catch (err) {
      setActionMsg(err.message || "Could not save your choice.");
    }
  }

  return (
    <div className="relative">
      {/* Backdrop hero band */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[360px] overflow-hidden sm:h-[440px]">
        {hasBackdrop ? (
          <img
            src={film.backdrop_url}
            alt=""
            onError={() => setBackdropFailed(true)}
            className="h-full w-full object-cover object-center opacity-55"
          />
        ) : (
          <div className="h-full w-full bg-gradient-to-b from-[#173041] via-[#101c24] to-[#0e0d0b]" />
        )}
        <div className="absolute inset-0 bg-gradient-to-b from-[#0e0d0b]/25 via-[#0e0d0b]/55 to-[#0e0d0b]" />
      </div>

      <main className="relative z-10 mx-auto max-w-6xl overflow-x-hidden px-3.5 pt-16 sm:px-8 sm:pt-20">
        {/* Hero: mobile uses 40% poster beside title/year/genres + details/buttons full width below; desktop stays identical */}
        <section className="md:grid md:grid-cols-[240px_1fr] md:items-start md:gap-12 lg:grid-cols-[270px_1fr]">
          {/* Mobile top row: poster (~40%) + title/meta/genres */}
          <div className="flex items-start gap-4 md:hidden">
            <div className="relative aspect-[2/3] w-[40%] max-w-[160px] shrink-0 overflow-hidden rounded-xl border border-white/12 bg-[#171512] shadow-2xl">
              {hasPoster ? (
                <img
                  src={film.poster_url}
                  alt={film.title}
                  onError={() => setPosterFailed(true)}
                  className="h-full w-full object-cover"
                />
              ) : (
                <>
                  <div
                    className={`h-full w-full bg-gradient-to-b ${pickFallbackGradient(film.tmdb_id)}`}
                  />
                  <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-black/85 to-transparent" />
                  <p className="absolute inset-x-0 bottom-0 p-2.5 text-xs font-semibold leading-snug text-[#f4f1ea]">
                    {film.title}
                  </p>
                </>
              )}
            </div>

            <div className="min-w-0 flex-1 pt-0.5">
              {metaParts.length > 0 && (
                <div className="inline-flex max-w-full flex-wrap items-center rounded-full border border-white/15 bg-black/40 px-2.5 py-0.5 text-[10px] font-medium tracking-[0.1em] text-[#c7c0b3]">
                  {metaParts.join(" · ")}
                </div>
              )}

              <h1 className="font-display mt-2.5 break-words text-3xl leading-[1.02] text-[#f4f1ea]">
                {film.title}
              </h1>

              {film.genres?.length > 0 && (
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {film.genres.map((genre) => (
                    <span
                      key={genre}
                      className="rounded-full border border-white/15 bg-white/[0.03] px-2.5 py-0.5 text-[11px] text-[#d6cfc2]"
                    >
                      {genre}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Desktop poster */}
          <div className="relative hidden aspect-[2/3] w-full overflow-hidden rounded-2xl border border-white/12 bg-[#171512] shadow-2xl md:block">
            {hasPoster ? (
              <img
                src={film.poster_url}
                alt={film.title}
                onError={() => setPosterFailed(true)}
                className="h-full w-full object-cover"
              />
            ) : (
              <>
                <div
                  className={`h-full w-full bg-gradient-to-b ${pickFallbackGradient(film.tmdb_id)}`}
                />
                <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-black/85 to-transparent" />
                <p className="absolute inset-x-0 bottom-0 p-4 text-sm font-semibold text-[#f4f1ea]">
                  {film.title}
                </p>
              </>
            )}
          </div>

          {/* Details (desktop includes title/meta/genres; mobile shows overview/cast/buttons full width below) */}
          <div className="mt-5 min-w-0 md:mt-0 md:pt-4">
            <div className="hidden md:block">
              {metaParts.length > 0 && (
                <div className="inline-flex flex-wrap items-center rounded-full border border-white/15 bg-black/40 px-3.5 py-1 text-[11px] font-medium tracking-[0.14em] text-[#c7c0b3]">
                  {metaParts.join(" · ")}
                </div>
              )}

              <h1 className="font-display mt-4 text-6xl leading-[0.98] text-[#f4f1ea] lg:text-7xl">
                {film.title}
              </h1>

              {film.genres?.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-2">
                  {film.genres.map((genre) => (
                    <span
                      key={genre}
                      className="rounded-full border border-white/15 bg-white/[0.03] px-3 py-1 text-xs text-[#d6cfc2]"
                    >
                      {genre}
                    </span>
                  ))}
                </div>
              )}
            </div>

            {film.overview && (
              <p className="max-w-2xl text-sm leading-relaxed text-[#b9b2a5] md:mt-5 md:text-[15px]">
                {film.overview}
              </p>
            )}

            {(film.director || film.top_cast?.length > 0) && (
              <p className="mt-4 text-xs leading-relaxed text-[#9e978b] sm:text-sm">
                {film.director && (
                  <>
                    <span className="text-[#cfc8bb]">Director:</span>{" "}
                    {film.director}
                  </>
                )}
                {film.director && film.top_cast?.length > 0 && " · "}
                {film.top_cast?.length > 0 && (
                  <>
                    <span className="text-[#cfc8bb]">Cast:</span>{" "}
                    {film.top_cast.slice(0, 4).join(", ")}
                  </>
                )}
              </p>
            )}

            {/* Action buttons: full width stacked on phone, inline pills on desktop */}
            <div className="mt-6 flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center">
              <button
                type="button"
                onClick={() => handleAction("like")}
                aria-pressed={activeStatus === "like"}
                className={`w-full rounded-full px-6 py-2.5 text-sm font-medium transition sm:w-auto ${
                  activeStatus === "like"
                    ? "bg-[#e6b061] text-[#11100d] ring-2 ring-[#e6b061]/50"
                    : "border border-[#e6b061]/60 bg-[#e6b061]/15 text-[#f4f1ea] hover:bg-[#e6b061] hover:text-[#11100d]"
                }`}
              >
                {activeStatus === "like" ? "Liked ✓" : "Like"}
              </button>
              <button
                type="button"
                onClick={() => handleAction("dislike")}
                aria-pressed={activeStatus === "dislike"}
                className={`w-full rounded-full border px-5 py-2.5 text-sm font-medium transition sm:w-auto ${
                  activeStatus === "dislike"
                    ? "border-white/70 bg-white/15 text-[#f4f1ea]"
                    : "border-white/18 bg-transparent text-[#f4f1ea] hover:border-white/40 hover:bg-white/5"
                }`}
              >
                {activeStatus === "dislike" ? "Disliked ✓" : "Dislike"}
              </button>
              <button
                type="button"
                onClick={() => handleAction("not_interested")}
                aria-pressed={activeStatus === "not_interested"}
                className={`w-full rounded-full border px-5 py-2.5 text-sm font-medium transition sm:w-auto ${
                  activeStatus === "not_interested"
                    ? "border-[#e6b061]/70 bg-[#e6b061]/15 text-[#e6b061]"
                    : "border-white/18 bg-transparent text-[#f4f1ea] hover:border-white/40 hover:bg-white/5"
                }`}
              >
                {activeStatus === "not_interested"
                  ? "Hidden ✓"
                  : "Not interested"}
              </button>
            </div>
            {(actionMsg || !user) && (
              <p className="mt-2.5 text-xs text-[#8f887c]">
                {actionMsg || "Sign in to save your choices."}
              </p>
            )}
          </div>
        </section>

        {/* More like this */}
        {recs.length > 0 && (
          <section className="mt-14 sm:mt-16">
            <h2 className="font-display text-3xl text-[#f4f1ea] sm:text-4xl">
              More like this
            </h2>
            <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 lg:gap-5">
              {recs.map((item) => (
                <FilmCard key={item.tmdb_id} item={item} />
              ))}
            </div>
          </section>
        )}

        {/* Same franchise (only when present) */}
        {sameFranchise.length > 0 && (
          <section className="mt-12">
            <h2 className="font-display text-2xl text-[#f4f1ea] sm:text-3xl">
              Same franchise
            </h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {sameFranchise.map((item) => (
                <OtherVersionCard key={item.tmdb_id} item={item} />
              ))}
            </div>
          </section>
        )}

        {/* Other versions (completely hidden when empty) */}
        {otherVersions.length > 0 && (
          <section className="mt-12">
            <h2 className="font-display text-2xl text-[#f4f1ea] sm:text-3xl">
              Other versions
            </h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {otherVersions.map((item) => (
                <OtherVersionCard key={item.tmdb_id} item={item} />
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
