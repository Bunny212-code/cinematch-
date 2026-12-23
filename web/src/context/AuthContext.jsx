import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { deleteMyFeedback, getMyFeedback, putMyFeedback } from "../lib/api";
import { isAuthConfigured, supabase } from "../lib/supabase";

const RETURN_TO_KEY = "cinematch_return_to";
const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [authLoading, setAuthLoading] = useState(isAuthConfigured);
  const [feedbackById, setFeedbackById] = useState({});

  const loadFeedback = useCallback(async (accessToken) => {
    if (!accessToken) {
      setFeedbackById({});
      return;
    }
    try {
      const data = await getMyFeedback(accessToken);
      const map = {};
      for (const item of data.liked || []) map[item.tmdb_id] = "like";
      for (const item of data.disliked || []) map[item.tmdb_id] = "dislike";
      for (const item of data.not_interested || []) map[item.tmdb_id] = "not_interested";
      setFeedbackById(map);
    } catch {
      // Keep current map if transient network issue
    }
  }, []);

  useEffect(() => {
    if (!supabase) {
      setAuthLoading(false);
      return;
    }

    supabase.auth.getSession().then(({ data }) => {
      const nextSession = data?.session || null;
      setSession(nextSession);
      setAuthLoading(false);
      if (nextSession?.access_token) {
        loadFeedback(nextSession.access_token);
      }
    });

    const { data: listener } = supabase.auth.onAuthStateChange(
      (_event, nextSession) => {
        setSession(nextSession);
        setAuthLoading(false);
        if (nextSession?.access_token) {
          loadFeedback(nextSession.access_token);
        } else {
          setFeedbackById({});
        }
      }
    );

    return () => {
      listener?.subscription?.unsubscribe();
    };
  }, [loadFeedback]);

  async function signInWithEmail(email, returnTo = "/film/157336") {
    if (!supabase) {
      throw new Error(
        "Sign-in is not configured yet. Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in Vercel."
      );
    }
    const safeReturn =
      typeof returnTo === "string" && returnTo.startsWith("/")
        ? returnTo
        : "/film/157336";
    sessionStorage.setItem(RETURN_TO_KEY, safeReturn);
    const redirectTo = `${window.location.origin}${safeReturn}`;
    const { error } = await supabase.auth.signInWithOtp({
      email: email.trim(),
      options: { emailRedirectTo: redirectTo },
    });
    if (error) {
      if (error.status === 429 || /rate|too many|seconds/i.test(error.message)) {
        throw new Error(
          "Too many sign-in link requests. Please wait a minute and try again."
        );
      }
      throw new Error(error.message || "Could not send sign-in link.");
    }
  }

  async function signOut() {
    setFeedbackById({});
    sessionStorage.removeItem(RETURN_TO_KEY);
    if (supabase) {
      await supabase.auth.signOut();
    }
    setSession(null);
  }

  async function toggleFilmFeedback(tmdbId, targetStatus) {
    const token = session?.access_token;
    if (!token) {
      throw new Error("Not signed in.");
    }
    const id = Number(tmdbId);
    const prevStatus = feedbackById[id] || null;
    const nextStatus = prevStatus === targetStatus ? null : targetStatus;

    // Optimistic update so the button reacts immediately
    setFeedbackById((prev) => {
      const copy = { ...prev };
      if (nextStatus === null) {
        delete copy[id];
      } else {
        copy[id] = nextStatus;
      }
      return copy;
    });

    try {
      if (nextStatus === null) {
        await deleteMyFeedback(token, id);
      } else {
        await putMyFeedback(token, id, nextStatus);
      }
    } catch (err) {
      // Roll back on failure
      setFeedbackById((prev) => {
        const copy = { ...prev };
        if (prevStatus === null) {
          delete copy[id];
        } else {
          copy[id] = prevStatus;
        }
        return copy;
      });
      throw err;
    }
  }

  const consumeReturnTo = () => {
    const val = sessionStorage.getItem(RETURN_TO_KEY);
    sessionStorage.removeItem(RETURN_TO_KEY);
    return val && val.startsWith("/") ? val : null;
  };

  return (
    <AuthContext.Provider
      value={{
        session,
        user: session?.user || null,
        authLoading,
        isAuthConfigured,
        feedbackById,
        signInWithEmail,
        signOut,
        toggleFilmFeedback,
        consumeReturnTo,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
