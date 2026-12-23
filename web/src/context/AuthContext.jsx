import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { deleteMyFeedback, getMyFeedback, putMyFeedback } from "../lib/api";
import { isAuthConfigured, supabase } from "../lib/supabase";

const RETURN_TO_KEY = "cinematch_return_to";
const AuthContext = createContext(null);

function friendlyAuthError(error, context = "login") {
  const msg = (error?.message || "").toLowerCase();
  if (error?.status === 429 || /rate|too many|seconds|limit/i.test(msg)) {
    return "Too many attempts. Please wait a minute and try again.";
  }
  if (/email not confirmed|confirm your email/i.test(msg)) {
    return "Please confirm your email address first — check your inbox for the confirmation link.";
  }
  if (/invalid login credentials|invalid credentials/i.test(msg)) {
    return "Invalid email or password. Please double-check and try again.";
  }
  if (context === "signup" && /already registered|already exists/i.test(msg)) {
    // Keep message neutral without exposing extra account details
    return "If you already have an account with this email, try logging in or use Forgot password.";
  }
  if (/password.*(short|least|characters)/i.test(msg)) {
    return "Password must be at least 8 characters long.";
  }
  return error?.message || "Something went wrong. Please try again.";
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [authLoading, setAuthLoading] = useState(isAuthConfigured);
  const [feedbackById, setFeedbackById] = useState({});
  const [feedbackLoaded, setFeedbackLoaded] = useState(false);
  const [isRecovery, setIsRecovery] = useState(false);

  const loadFeedback = useCallback(async (accessToken) => {
    if (!accessToken) {
      setFeedbackById({});
      setFeedbackLoaded(false);
      return;
    }
    try {
      const data = await getMyFeedback(accessToken);
      const map = {};
      for (const item of data.liked || []) map[item.tmdb_id] = "like";
      for (const item of data.disliked || []) map[item.tmdb_id] = "dislike";
      for (const item of data.not_interested || []) map[item.tmdb_id] = "not_interested";
      setFeedbackById(map);
      setFeedbackLoaded(true);
    } catch {
      // Keep current map on transient network error
      setFeedbackLoaded(true);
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
      (event, nextSession) => {
        if (event === "PASSWORD_RECOVERY") {
          setIsRecovery(true);
        }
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

  function _saveReturnTo(returnTo) {
    const safeReturn =
      typeof returnTo === "string" && returnTo.startsWith("/") && !returnTo.startsWith("/signin")
        ? returnTo
        : "/film/157336";
    sessionStorage.setItem(RETURN_TO_KEY, safeReturn);
    return safeReturn;
  }

  async function signInWithEmail(email, returnTo = "/film/157336") {
    if (!supabase) {
      throw new Error(
        "Sign-in is not configured yet. Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in Vercel."
      );
    }
    const safeReturn = _saveReturnTo(returnTo);
    const { error } = await supabase.auth.signInWithOtp({
      email: email.trim(),
      options: { emailRedirectTo: `${window.location.origin}${safeReturn}` },
    });
    if (error) {
      throw new Error(friendlyAuthError(error, "magic"));
    }
  }

  async function signInWithPassword(email, password, returnTo = "/film/157336") {
    if (!supabase) {
      throw new Error(
        "Sign-in is not configured yet. Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in Vercel."
      );
    }
    _saveReturnTo(returnTo);
    const { error } = await supabase.auth.signInWithPassword({
      email: email.trim(),
      password,
    });
    if (error) {
      throw new Error(friendlyAuthError(error, "login"));
    }
  }

  async function signUpWithPassword(email, password, returnTo = "/film/157336") {
    if (!supabase) {
      throw new Error(
        "Sign-in is not configured yet. Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in Vercel."
      );
    }
    if (!password || password.length < 8) {
      throw new Error("Password must be at least 8 characters long.");
    }
    const safeReturn = _saveReturnTo(returnTo);
    const { error } = await supabase.auth.signUp({
      email: email.trim(),
      password,
      options: { emailRedirectTo: `${window.location.origin}${safeReturn}` },
    });
    if (error) {
      throw new Error(friendlyAuthError(error, "signup"));
    }
  }

  async function sendPasswordReset(email) {
    if (!supabase) {
      throw new Error(
        "Sign-in is not configured yet. Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in Vercel."
      );
    }
    const { error } = await supabase.auth.resetPasswordForEmail(email.trim(), {
      redirectTo: `${window.location.origin}/reset-password`,
    });
    if (error) {
      throw new Error(friendlyAuthError(error, "reset"));
    }
  }

  async function updatePassword(newPassword) {
    if (!supabase) {
      throw new Error("Sign-in is not configured yet.");
    }
    if (!newPassword || newPassword.length < 8) {
      throw new Error("Password must be at least 8 characters long.");
    }
    const { error } = await supabase.auth.updateUser({ password: newPassword });
    if (error) {
      throw new Error(friendlyAuthError(error, "reset"));
    }
    setIsRecovery(false);
  }

  async function signOut() {
    setFeedbackById({});
    setIsRecovery(false);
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

  const userId = session?.user?.id || null;
  const onboardingDoneKey = userId ? `cinematch_onboarding_done_${userId}` : null;
  const hasCompletedOrSkippedOnboarding = onboardingDoneKey
    ? localStorage.getItem(onboardingDoneKey) === "true"
    : false;
  const hasAnyFeedback = Object.keys(feedbackById).length > 0;
  const needsOnboarding = Boolean(
    userId && feedbackLoaded && !hasAnyFeedback && !hasCompletedOrSkippedOnboarding
  );

  const markOnboardingDone = () => {
    if (onboardingDoneKey) {
      localStorage.setItem(onboardingDoneKey, "true");
    }
  };

  const refreshFeedback = async () => {
    if (session?.access_token) {
      await loadFeedback(session.access_token);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        session,
        user: session?.user || null,
        authLoading,
        isRecovery,
        isAuthConfigured,
        feedbackById,
        feedbackLoaded,
        needsOnboarding,
        markOnboardingDone,
        refreshFeedback,
        signInWithEmail,
        signInWithPassword,
        signUpWithPassword,
        sendPasswordReset,
        updatePassword,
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
