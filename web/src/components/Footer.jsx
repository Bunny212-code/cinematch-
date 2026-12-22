export default function Footer() {
  return (
    <footer className="mt-16 border-t border-white/10 py-8">
      <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-2 px-5 text-xs text-[#8f887c] sm:flex-row sm:items-center sm:px-8">
        <p className="font-display text-lg text-[#f4f1ea]/80">CineMatch</p>
        <p>
          This product uses the TMDB API but is not endorsed or certified by
          TMDB.
        </p>
      </div>
    </footer>
  );
}
