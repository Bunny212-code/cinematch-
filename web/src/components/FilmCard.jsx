import { useState } from "react";
import { Link } from "react-router-dom";
import { formatLanguage } from "../lib/api";

const FALLBACK_GRADIENTS = [
  "from-[#1b3648] via-[#13222e] to-[#0b0f13]",
  "from-[#3a2039] via-[#241625] to-[#0e0c10]",
  "from-[#2d3e24] via-[#1a2515] to-[#0c0e0b]",
  "from-[#42201f] via-[#251313] to-[#0f0b0b]",
  "from-[#1f2e4b] via-[#141c2f] to-[#0b0d12]",
];

export function pickFallbackGradient(seed) {
  const idx = Math.abs(Number(seed) || 0) % FALLBACK_GRADIENTS.length;
  return FALLBACK_GRADIENTS[idx];
}

export default function FilmCard({ item }) {
  const [imgFailed, setImgFailed] = useState(false);
  const [tilt, setTilt] = useState({ rx: 0, ry: 0 });

  const hasPoster = Boolean(item.poster_url) && !imgFailed;
  const metaText = [item.year, formatLanguage(item.language)]
    .filter(Boolean)
    .join(" · ");
  const caption = item.limited_data
    ? "Limited info — sparse metadata"
    : item.reason || "";

  function handleMove(e) {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width;
    const y = (e.clientY - rect.top) / rect.height;
    setTilt({
      rx: (0.5 - y) * 6,
      ry: (x - 0.5) * 6,
    });
  }

  return (
    <Link
      to={`/film/${item.tmdb_id}`}
      className="group block focus:outline-none"
      onMouseMove={handleMove}
      onMouseLeave={() => setTilt({ rx: 0, ry: 0 })}
    >
      <div
        className="relative aspect-[2/3] w-full overflow-hidden rounded-xl border border-white/10 bg-[#171512] shadow-lg transition-transform duration-150 ease-out group-hover:border-[#e6b061]/45 group-hover:shadow-2xl"
        style={{
          transform: `perspective(700px) rotateX(${tilt.rx.toFixed(2)}deg) rotateY(${tilt.ry.toFixed(2)}deg)`,
        }}
      >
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
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-2/5 bg-gradient-to-t from-black/90 via-black/45 to-transparent" />
            <div className="absolute inset-x-0 bottom-0 p-3">
              <p className="line-clamp-2 text-xs font-semibold leading-snug text-[#f4f1ea] sm:text-sm">
                {item.title}
              </p>
            </div>
          </>
        )}

        {item.limited_data && (
          <span className="absolute top-2 right-2 rounded-full border border-[#e6b061]/40 bg-black/75 px-2 py-0.5 text-[10px] font-medium text-[#e6b061] backdrop-blur-sm">
            Limited info
          </span>
        )}
      </div>

      <div className="mt-2.5 space-y-0.5">
        <p className="line-clamp-1 text-sm font-medium leading-snug text-[#f4f1ea] transition group-hover:text-[#e6b061]">
          {item.title}
        </p>
        {metaText && (
          <p className="truncate text-[11px] text-[#8f887c]">{metaText}</p>
        )}
        {caption && (
          <p
            className={`line-clamp-2 pt-0.5 text-xs leading-relaxed ${
              item.limited_data ? "text-[#c79d60]" : "text-[#9e978b]"
            }`}
          >
            {caption}
          </p>
        )}
      </div>
    </Link>
  );
}
