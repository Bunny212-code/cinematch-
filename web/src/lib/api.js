const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(
  /\/+$/,
  ""
);

// Notify UI when an API call takes >3s (e.g. Render free tier waking up from sleep)
const slowListeners = new Set();
let activeSlowCount = 0;

export function subscribeSlowServer(listener) {
  slowListeners.add(listener);
  return () => slowListeners.delete(listener);
}

function notifySlow() {
  const isSlow = activeSlowCount > 0;
  slowListeners.forEach((fn) => fn(isSlow));
}

async function apiFetch(url, options) {
  let flaggedSlow = false;
  const timer = setTimeout(() => {
    flaggedSlow = true;
    activeSlowCount += 1;
    notifySlow();
  }, 3000);
  try {
    return await fetch(url, options);
  } finally {
    clearTimeout(timer);
    if (flaggedSlow) {
      activeSlowCount = Math.max(0, activeSlowCount - 1);
      notifySlow();
    }
  }
}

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
  const res = await apiFetch(`${API_BASE}/film/${tmdbId}`, { signal });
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
  const res = await apiFetch(`${API_BASE}/recommend/${tmdbId}?n=${n}`, { signal });
  if (!res.ok) {
    throw new Error(`Could not load recommendations (HTTP ${res.status}).`);
  }
  return res.json();
}

export async function searchFilms(
  { q, limit = 20, language = "", genre = "", exact = false, dropdown = false },
  signal
) {
  const params = new URLSearchParams({ q, limit: String(limit) });
  if (language) params.set("language", language);
  if (genre) params.set("genre", genre);
  if (exact) params.set("exact", "true");
  if (dropdown) params.set("dropdown", "true");
  const res = await apiFetch(`${API_BASE}/search?${params.toString()}`, { signal });
  if (!res.ok) {
    throw new Error(`Could not search films (HTTP ${res.status}).`);
  }
  return res.json();
}

export async function getFilterMeta(signal) {
  const res = await apiFetch(`${API_BASE}/meta/filters`, { signal });
  if (!res.ok) {
    throw new Error(`Could not load filters (HTTP ${res.status}).`);
  }
  return res.json();
}

export async function getPopular(limit = 12, signal) {
  const res = await apiFetch(`${API_BASE}/popular?limit=${limit}`, { signal });
  if (!res.ok) {
    throw new Error(`Could not load popular films (HTTP ${res.status}).`);
  }
  return res.json();
}

export async function getFilterMetaFiltered(
  { language = "", genre = "", familyFriendly = false } = {},
  signal
) {
  const params = new URLSearchParams();
  if (language) params.set("language", language);
  if (genre) params.set("genre", genre);
  if (familyFriendly) params.set("family_friendly", "true");
  const qs = params.toString();
  const res = await apiFetch(`${API_BASE}/meta/filters${qs ? `?${qs}` : ""}`, {
    signal,
  });
  if (!res.ok) {
    throw new Error(`Could not load filters (HTTP ${res.status}).`);
  }
  return res.json();
}

export async function browseFilms(
  {
    language = "",
    genre = "",
    familyFriendly = false,
    sort = "popular",
    offset = 0,
    limit = 24,
  } = {},
  signal
) {
  const params = new URLSearchParams({
    sort,
    offset: String(offset),
    limit: String(limit),
  });
  if (language) params.set("language", language);
  if (genre) params.set("genre", genre);
  if (familyFriendly) params.set("family_friendly", "true");
  const res = await apiFetch(`${API_BASE}/films?${params.toString()}`, { signal });
  if (!res.ok) {
    throw new Error(`Could not load films (HTTP ${res.status}).`);
  }
  return res.json();
}

async function readApiError(res, fallback) {
  try {
    const data = await res.json();
    if (data?.detail) return `${fallback}: ${data.detail}`;
  } catch {
    // ignore non-JSON error body
  }
  return `${fallback} (HTTP ${res.status}).`;
}

export async function getMyFeedback(
  accessToken,
  { sort = "recent", offset = 0, limit = 48 } = {},
  signal
) {
  const params = new URLSearchParams({
    sort,
    offset: String(offset),
    limit: String(limit),
  });
  const res = await apiFetch(`${API_BASE}/me/feedback?${params.toString()}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    signal,
  });
  if (!res.ok) {
    throw new Error(await readApiError(res, "Could not load your saved list"));
  }
  return res.json();
}

export async function putMyFeedback(accessToken, tmdbId, status) {
  const res = await apiFetch(`${API_BASE}/me/feedback/${tmdbId}`, {
    method: "PUT",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ status }),
  });
  if (!res.ok) {
    throw new Error(await readApiError(res, "Could not save choice"));
  }
  return res.json();
}

export async function deleteMyFeedback(accessToken, tmdbId) {
  const res = await apiFetch(`${API_BASE}/me/feedback/${tmdbId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) {
    throw new Error(await readApiError(res, "Could not remove choice"));
  }
  return res.json();
}

export async function getOnboardingFilms({ language = "", q = "" } = {}, signal) {
  const params = new URLSearchParams();
  if (language) params.set("language", language);
  if (q && q.trim()) params.set("q", q.trim());
  const qs = params.toString();
  const res = await apiFetch(`${API_BASE}/onboarding/films${qs ? `?${qs}` : ""}`, {
    signal,
  });
  if (!res.ok) {
    throw new Error(await readApiError(res, "Could not load onboarding films"));
  }
  return res.json();
}

export async function postOnboarding(accessToken, tmdbIds) {
  const res = await apiFetch(`${API_BASE}/me/onboarding`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ tmdb_ids: tmdbIds }),
  });
  if (!res.ok) {
    throw new Error(await readApiError(res, "Could not save your picks"));
  }
  return res.json();
}

export async function getForYouPopular(signal) {
  const res = await apiFetch(`${API_BASE}/for-you/popular`, { signal });
  if (!res.ok) {
    throw new Error(await readApiError(res, "Could not load recommendations"));
  }
  return res.json();
}

export async function getMyForYou(accessToken, signal) {
  const res = await apiFetch(`${API_BASE}/me/for-you`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    signal,
  });
  if (!res.ok) {
    throw new Error(await readApiError(res, "Could not load your recommendations"));
  }
  return res.json();
}

export async function deleteMyAccount(accessToken) {
  const res = await apiFetch(`${API_BASE}/me`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (res.status === 204 || res.ok) {
    return true;
  }
  throw new Error(await readApiError(res, "Could not delete your account"));
}
