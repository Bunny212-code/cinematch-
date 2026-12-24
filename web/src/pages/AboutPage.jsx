import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { deleteMyAccount } from "../lib/api";

export const PROJECT_STATUS_NOTE =
  "CineMatch is a personal project, not a commercial product.";

const TMDB_ATTRIBUTION_LINE =
  "This product uses the TMDB API but is not endorsed or certified by TMDB.";

export default function AboutPage() {
  const { user, session, signOut } = useAuth();
  const navigate = useNavigate();

  const [logoMissing, setLogoMissing] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState("");

  async function handleConfirmDelete() {
    if (!session?.access_token || deleting) return;
    setDeleting(true);
    setDeleteError("");
    try {
      await deleteMyAccount(session.access_token);
      await signOut();
      navigate("/", { replace: true });
    } catch (err) {
      setDeleteError(
        err?.message || "Could not delete your account. Please try again."
      );
      setDeleting(false);
    }
  }

  return (
    <main className="mx-auto max-w-6xl px-4 pb-16 pt-24 sm:px-8 sm:pt-28">
      <div className="grid gap-10 lg:grid-cols-[1.2fr_0.9fr] lg:items-start lg:gap-14">
        {/* Left column: About, How it works, Labels */}
        <div className="min-w-0 space-y-10">
          <section>
            <span className="inline-block rounded-full border border-white/15 bg-[#171512] px-3 py-1 text-[11px] font-medium uppercase tracking-[0.14em] text-[#c9c2b5]">
              About
            </span>
            <h1 className="mt-4 font-display text-4xl leading-[1.06] text-[#f4f1ea] sm:text-5xl">
              Films you’ll actually want next.
            </h1>
            <p className="mt-4 max-w-xl text-base leading-relaxed text-[#d6d0c4]">
              CineMatch helps you discover your next film across Hollywood,
              Telugu and other Indian cinema, and world cinema by what stories
              are actually about—not only what is popular. It matches films from
              a curated catalog so you can explore quickly without endless
              scrolling.
            </p>
          </section>

          <section className="border-t border-white/10 pt-8">
            <h2 className="font-display text-2xl text-[#f4f1ea] sm:text-3xl">
              How recommendations work
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#d6d0c4] sm:text-base">
              CineMatch compares plot summaries, genres, and keywords across a
              catalog of <strong className="font-medium text-[#f4f1ea]">5,251 films in 22 languages</strong>.
              Some films have sparse metadata or few votes; those are clearly
              marked with a <span className="rounded bg-[#1f1c18] px-1.5 py-0.5 text-xs font-medium text-[#e6b061]">Limited info</span>{" "}
              badge.
            </p>

            <ol className="mt-5 divide-y divide-white/10 border-y border-white/10">
              <li className="flex items-start gap-4 py-4">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-white/20 text-xs font-medium text-[#e6b061]">
                  1
                </span>
                <div>
                  <h3 className="text-sm font-semibold text-[#f4f1ea]">Like</h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#c9c2b5]">
                    Saved in My list. Up to your 4 most recent likes build the{" "}
                    “Because you liked…” rows and the Top pick on For you. Your
                    most common liked language also powers the “Popular in…”
                    row, and liked films are excluded from repeating there.
                  </p>
                </div>
              </li>
              <li className="flex items-start gap-4 py-4">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-white/20 text-xs font-medium text-[#e6b061]">
                  2
                </span>
                <div>
                  <h3 className="text-sm font-semibold text-[#f4f1ea]">
                    Dislike
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#c9c2b5]">
                    Saved in My list under Disliked and excluded from appearing
                    on For you. It does not currently re-rank similar films.
                  </p>
                </div>
              </li>
              <li className="flex items-start gap-4 py-4">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-white/20 text-xs font-medium text-[#e6b061]">
                  3
                </span>
                <div>
                  <h3 className="text-sm font-semibold text-[#f4f1ea]">
                    Not interested
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#c9c2b5]">
                    Saved on your Not interested page and excluded from For you.
                    You can undo it anytime, and it does not currently re-rank
                    similar films.
                  </p>
                </div>
              </li>
            </ol>

            <p className="mt-4 text-sm leading-relaxed text-[#c9c2b5]">
              Recommendations are not perfect—some matches will miss, especially
              for films with limited information or fewer similar titles in the
              catalog.
            </p>
          </section>

          <section className="border-t border-white/10 pt-8">
            <h2 className="font-display text-2xl text-[#f4f1ea] sm:text-3xl">
              Labels
            </h2>
            <dl className="mt-4 space-y-4">
              <div className="rounded-2xl border border-white/10 bg-[#171512] p-4">
                <dt className="text-sm font-semibold text-[#f4f1ea]">
                  Family &amp; animation
                </dt>
                <dd className="mt-1 text-sm leading-relaxed text-[#c9c2b5]">
                  Films marked suitable for general or family viewing—including
                  animated features—while keeping Horror, Thriller, Crime, War,
                  and mature or uncertified live-action films filtered out when
                  Family friendly is turned on.
                </dd>
              </div>
              <div className="rounded-2xl border border-white/10 bg-[#171512] p-4">
                <dt className="text-sm font-semibold text-[#f4f1ea]">Mature</dt>
                <dd className="mt-1 text-sm leading-relaxed text-[#c9c2b5]">
                  Films intended for older audiences. The Mature label includes
                  violent content as well as sexual content, strong language, or
                  intense themes.
                </dd>
              </div>
            </dl>
          </section>
        </div>

        {/* Right column: Data & privacy + Credits card */}
        <aside className="min-w-0 space-y-6">
          <section className="rounded-3xl border border-white/12 bg-[#171512] p-5 sm:p-7">
            <span className="inline-block rounded-full border border-white/15 bg-[#0e0d0b] px-3 py-1 text-[11px] font-medium uppercase tracking-[0.14em] text-[#c9c2b5]">
              Data &amp; privacy
            </span>
            <h2 className="mt-3 font-display text-3xl text-[#f4f1ea]">
              Your account data
            </h2>
            <div className="mt-3 space-y-3 text-sm leading-relaxed text-[#d6d0c4]">
              <p>
                If you create an account, we store your email address and
                account ID in Supabase Auth, and each film choice you make as{" "}
                <code className="rounded bg-[#0e0d0b] px-1.5 py-0.5 text-xs text-[#e6b061]">
                  (user_id, tmdb_id, status, created_at)
                </code>{" "}
                in a row-level-secured database table so only you can access
                your list. Passwords are handled directly by Supabase Auth and
                are never seen or stored by CineMatch’s API.
              </p>
              <p>Nothing is sold or shared with advertisers or third parties.</p>
              <p>
                Our hosting providers, Vercel and Render, may keep standard
                server logs (such as request timestamps, paths, and IP
                addresses) to run and secure the service.
              </p>
            </div>

            <div className="mt-6 border-t border-white/10 pt-5">
              {user ? (
                <div>
                  <p className="text-xs text-[#c9c2b5]">
                    Signed in as{" "}
                    <span className="font-medium text-[#f4f1ea]">
                      {user.email}
                    </span>
                  </p>

                  {!confirmOpen ? (
                    <button
                      type="button"
                      onClick={() => {
                        setDeleteError("");
                        setConfirmOpen(true);
                      }}
                      className="mt-3 w-full rounded-full border border-red-400/50 bg-red-500/10 px-4 py-2.5 text-sm font-medium text-red-200 transition hover:border-red-300 hover:bg-red-500/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#e6b061]"
                    >
                      Delete my account
                    </button>
                  ) : (
                    <div
                      role="alertdialog"
                      aria-labelledby="delete-account-title"
                      aria-describedby="delete-account-desc"
                      className="mt-3 rounded-2xl border border-red-400/40 bg-[#0e0d0b] p-4"
                    >
                      <h3
                        id="delete-account-title"
                        className="text-sm font-semibold text-[#f4f1ea]"
                      >
                        Permanently delete your account?
                      </h3>
                      <p
                        id="delete-account-desc"
                        className="mt-1 text-xs leading-relaxed text-[#c9c2b5]"
                      >
                        This removes all of your liked, disliked, and hidden
                        films and deletes your sign-in account. You can’t undo
                        this.
                      </p>
                      <div className="mt-4 flex flex-col gap-2 sm:flex-row">
                        <button
                          type="button"
                          onClick={() => {
                            setConfirmOpen(false);
                            setDeleteError("");
                          }}
                          disabled={deleting}
                          autoFocus
                          className="flex-1 rounded-full border border-white/25 bg-white/5 px-4 py-2 text-sm font-medium text-[#f4f1ea] transition hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#e6b061] disabled:opacity-50"
                        >
                          Cancel
                        </button>
                        <button
                          type="button"
                          onClick={handleConfirmDelete}
                          disabled={deleting}
                          className="flex-1 rounded-full bg-red-500 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#e6b061] disabled:opacity-50"
                        >
                          {deleting ? "Deleting…" : "Yes, delete"}
                        </button>
                      </div>
                    </div>
                  )}

                  {deleteError && (
                    <p
                      role="alert"
                      className="mt-3 text-xs leading-relaxed text-red-300"
                    >
                      {deleteError}
                    </p>
                  )}
                </div>
              ) : (
                <div className="flex flex-col gap-2">
                  <p className="text-xs leading-relaxed text-[#c9c2b5]">
                    Sign in to manage or delete your account and saved choices.
                  </p>
                  <Link
                    to="/signin?next=/about"
                    className="inline-flex w-full items-center justify-center rounded-full bg-[#e6b061] px-4 py-2.5 text-sm font-semibold text-[#11100d] transition hover:bg-[#f0be74] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#f4f1ea]"
                  >
                    Sign in
                  </Link>
                </div>
              )}
            </div>
          </section>

          <section className="rounded-3xl border border-white/12 bg-[#171512] p-5 sm:p-7">
            <span className="inline-block rounded-full border border-white/15 bg-[#0e0d0b] px-3 py-1 text-[11px] font-medium uppercase tracking-[0.14em] text-[#c9c2b5]">
              Credits
            </span>

            <div className="mt-4 flex flex-col gap-3">
              {!logoMissing ? (
                <img
                  src="/tmdb-logo.svg"
                  alt="The Movie Database (TMDB)"
                  className="h-4 w-auto max-w-[140px] self-start object-contain"
                  onError={() => setLogoMissing(true)}
                />
              ) : (
                <div className="inline-flex max-w-full flex-col gap-1 self-start rounded-lg border border-dashed border-white/25 bg-[#0e0d0b] px-3 py-2 text-xs text-[#c9c2b5]">
                  <span className="font-semibold tracking-wider text-[#f4f1ea]">
                    TMDB LOGO PLACEHOLDER
                  </span>
                  <span>
                    Save the official SVG to{" "}
                    <code className="text-[#e6b061]">
                      web/public/tmdb-logo.svg
                    </code>
                  </span>
                </div>
              )}

              <p className="text-sm leading-relaxed text-[#d6d0c4]">
                {TMDB_ATTRIBUTION_LINE}
              </p>
              <p className="border-t border-white/10 pt-3 text-xs leading-relaxed text-[#c9c2b5]">
                {PROJECT_STATUS_NOTE}
              </p>
            </div>
          </section>
        </aside>
      </div>
    </main>
  );
}
