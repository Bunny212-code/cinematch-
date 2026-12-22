const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(
  /\/+$/,
  ""
);

const LANGUAGE_NAMES = {
  en: "ENGLISH",
  hi: "HINDI",
  te: "TELUGU",
  ta: "TAMIL",
  ml: "MALAYALAM",
  kn: "KANNADA",
  bn: "BENGALI",
  mr: "MARATHI",
  ko: "KOREAN",
  ja: "JAPANESE",
  zh: "CHINESE",
  fr: "FRENCH",
  es: "SPANISH",
  it: "ITALIAN",
  de: "GERMAN",
  pt: "PORTUGUESE",
  ru: "RUSSIAN",
  tr: "TURKISH",
  th: "THAI",
  id: "INDONESIAN",
  sv: "SWEDISH",
  pl: "POLISH",
};

export function formatLanguage(code) {
  if (!code) return "";
  return LANGUAGE_NAMES[code.toLowerCase()] || code.toUpperCase();
}

export async function getFilm(tmdbId, signal) {
  const res = await fetch(`${API_BASE}/film/${tmdbId}`, { signal });
  if (res.status === 404) {
    const err = new Error("Film not found.");
    err.status = 404;
    throw err;
  }
  if (!res.ok) {
    throw new Error(`Could not load film (HTTP ${res.status}).`);
  }
  return res.json();
}

export async function getRecommendations(tmdbId, n = 10, signal) {
  const res = await fetch(`${API_BASE}/recommend/${tmdbId}?n=${n}`, { signal });
  if (!res.ok) {
    throw new Error(`Could not load recommendations (HTTP ${res.status}).`);
  }
  return res.json();
}
