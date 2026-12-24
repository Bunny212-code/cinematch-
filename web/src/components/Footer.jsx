import { Link } from "react-router-dom";

export default function Footer() {
  return (
    <footer className="mt-16 border-t border-white/10 py-8">
      <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-3 px-5 text-xs text-[#b4ad9f] sm:flex-row sm:items-center sm:px-8">
        <div className="flex flex-wrap items-center gap-4">
          <Link
            to="/"
            className="font-display text-lg text-[#f4f1ea]/90 transition hover:text-[#e6b061] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#e6b061]"
          >
            CineMatch
          </Link>
          <Link
            to="/about"
            className="text-xs text-[#d6d0c4] underline-offset-4 transition hover:text-[#e6b061] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#e6b061]"
          >
            About &amp; credits
          </Link>
        </div>
        <p>
          This product uses the TMDB API but is not endorsed or certified by
          TMDB.
        </p>
      </div>
    </footer>
  );
}
