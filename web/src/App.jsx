import { useEffect, useState } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import Footer from "./components/Footer";
import MenuPill from "./components/MenuPill";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { subscribeSlowServer } from "./lib/api";
import AboutPage from "./pages/AboutPage";
import BrowsePage from "./pages/BrowsePage";
import FilmPage from "./pages/FilmPage";
import ForYouPage from "./pages/ForYouPage";
import MyListPage from "./pages/MyListPage";
import NotInterestedPage from "./pages/NotInterestedPage";
import OnboardingPage from "./pages/OnboardingPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import SearchPage from "./pages/SearchPage";
import SignInPage from "./pages/SignInPage";

function AppShell() {
  const { user } = useAuth();
  const [wakingUp, setWakingUp] = useState(false);

  useEffect(() => subscribeSlowServer(setWakingUp), []);

  return (
    <BrowserRouter>
      <div className="min-h-screen bg-[#0e0d0b] text-[#f4f1ea]">
        <header className="pointer-events-none fixed inset-x-0 top-0 z-50">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-3.5 py-3 sm:px-8 sm:py-4">
            <div className="pointer-events-auto shrink-0">
              <MenuPill />
            </div>
            <div className="pointer-events-auto flex shrink-0 items-center gap-2.5">
              <Link
                to="/"
                className="shrink-0 whitespace-nowrap font-display text-xl text-[#f4f1ea] transition hover:text-[#e6b061] sm:text-2xl"
              >
                CineMatch
              </Link>
              {user && (
                <Link
                  to="/my-list"
                  title={`${user.email} — My list`}
                  className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#e6b061] text-xs font-semibold uppercase text-[#11100d] transition hover:bg-[#f0be74]"
                >
                  {(user.email || "?")[0]}
                </Link>
              )}
            </div>
          </div>
        </header>

        {wakingUp && (
          <div className="fixed inset-x-0 bottom-4 z-50 flex justify-center px-4">
            <div className="rounded-full border border-[#e6b061]/40 bg-[#161411]/95 px-4 py-2 text-xs text-[#f4f1ea] shadow-2xl backdrop-blur-md">
              Waking up the server… free hosting takes 30–60 seconds after a break.
            </div>
          </div>
        )}

        <Routes>
          <Route path="/" element={<ForYouPage />} />
          <Route path="/for-you" element={<ForYouPage />} />
          <Route path="/film/:id" element={<FilmPage />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/browse" element={<BrowsePage />} />
          <Route path="/onboarding" element={<OnboardingPage />} />
          <Route path="/my-list" element={<MyListPage />} />
          <Route path="/not-interested" element={<NotInterestedPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="/signin" element={<SignInPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>

        <Footer />
      </div>
    </BrowserRouter>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppShell />
    </AuthProvider>
  );
}
