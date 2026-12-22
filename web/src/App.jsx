import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import Footer from "./components/Footer";
import MenuPill from "./components/MenuPill";
import BrowsePage from "./pages/BrowsePage";
import FilmPage from "./pages/FilmPage";
import SearchPage from "./pages/SearchPage";

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-[#0e0d0b] text-[#f4f1ea]">
        <header className="pointer-events-none fixed inset-x-0 top-0 z-50">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4 sm:px-8">
            <div className="pointer-events-auto">
              <MenuPill />
            </div>
            <Link
              to="/film/157336"
              className="pointer-events-auto font-display text-2xl text-[#f4f1ea] transition hover:text-[#e6b061]"
            >
              CineMatch
            </Link>
          </div>
        </header>

        <Routes>
          <Route path="/" element={<Navigate to="/film/157336" replace />} />
          <Route path="/film/:id" element={<FilmPage />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/browse" element={<BrowsePage />} />
          <Route path="*" element={<Navigate to="/film/157336" replace />} />
        </Routes>

        <Footer />
      </div>
    </BrowserRouter>
  );
}
