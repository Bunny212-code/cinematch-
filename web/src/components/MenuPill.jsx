import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const MENU_ITEMS = [
  { label: "For you", to: "/", ready: true },
  { label: "Film", to: "/film/157336", ready: true },
  { label: "Search", to: "/search", ready: true },
  { label: "Browse films", to: "/browse", ready: true },
  { label: "Pick your favourites", to: "/onboarding", ready: true },
  { label: "Sign in", to: "/signin", ready: true, hideWhenSignedIn: true },
  { label: "My list", to: "/my-list", ready: true },
  { label: "Not interested", to: "/not-interested", ready: true },
  { label: "About", to: "/about", ready: true },
];

export default function MenuPill() {
  const { user, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const [cursorY, setCursorY] = useState(null);
  const containerRef = useRef(null);
  const listRef = useRef(null);

  useEffect(() => {
    function handleOutside(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
        setCursorY(null);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  function getScale(index) {
    if (cursorY === null || !listRef.current) return 1;
    const items = listRef.current.querySelectorAll("[data-menu-row]");
    const el = items[index];
    if (!el) return 1;
    const rect = el.getBoundingClientRect();
    const listRect = listRef.current.getBoundingClientRect();
    const center = rect.top - listRect.top + rect.height / 2;
    const dist = Math.abs(cursorY - center);
    const maxDist = 90;
    if (dist >= maxDist) return 1;
    const factor = 1 - dist / maxDist;
    return 1 + factor * 0.24;
  }

  return (
    <div ref={containerRef} className="relative z-40">
      <button
        type="button"
        onClick={() => {
          setOpen((v) => !v);
          setCursorY(null);
        }}
        aria-expanded={open}
        aria-label="Open menu"
        className="flex items-center gap-2 rounded-full border border-white/15 bg-[#171512]/90 py-1 pl-1.5 pr-3.5 text-xs font-medium text-[#f4f1ea] shadow-lg backdrop-blur-md transition hover:border-[#e6b061]/50 sm:gap-3 sm:py-1.5 sm:pl-2 sm:pr-5 sm:text-sm"
      >
        <span className="flex h-6 w-6 items-center justify-center rounded-full border border-white/25 bg-black/30 sm:h-7 sm:w-7">
          <svg
            width="13"
            height="10"
            viewBox="0 0 13 10"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M1 1.5H12M1 5H12M1 8.5H12"
              stroke="currentColor"
              strokeWidth="1.4"
              strokeLinecap="round"
            />
          </svg>
        </span>
        <span>Menu</span>
      </button>

      {open && (
        <div
          ref={listRef}
          onMouseMove={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            setCursorY(e.clientY - rect.top);
          }}
          onMouseLeave={() => setCursorY(null)}
          className="absolute left-0 mt-3 w-56 max-w-[calc(100vw-1.75rem)] rounded-2xl border border-white/12 bg-[#161411]/95 p-3 shadow-2xl backdrop-blur-xl"
        >
          <ul className="flex flex-col gap-1">
            {MENU_ITEMS.filter((item) => !(user && item.hideWhenSignedIn)).map(
              (item, idx) => {
                const scale = getScale(idx);
                const textStyle = {
                  transform: `scale(${scale.toFixed(3)})`,
                  transformOrigin: "left center",
                  transition: "transform 120ms ease-out, color 120ms ease-out",
                };

                return (
                  <li key={item.label} data-menu-row>
                    {item.ready ? (
                      <Link
                        to={item.to}
                        onClick={() => setOpen(false)}
                        className="flex items-center justify-between rounded-xl px-3 py-2 text-[#f4f1ea] hover:bg-white/5 hover:text-[#e6b061]"
                      >
                        <span
                          className="font-display inline-block text-2xl leading-none"
                          style={textStyle}
                        >
                          {item.label}
                        </span>
                      </Link>
                    ) : (
                      <div className="flex items-center justify-between rounded-xl px-3 py-2 text-[#7e786e]">
                        <span
                          className="font-display inline-block text-2xl leading-none"
                          style={textStyle}
                        >
                          {item.label}
                        </span>
                        <span className="text-[10px] uppercase tracking-wider text-white/30">
                          Soon
                        </span>
                      </div>
                    )}
                  </li>
                );
              }
            )}
          </ul>

          {user && (
            <div className="mt-3 border-t border-white/10 pt-3">
              <div className="flex items-center gap-2.5 px-2">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#e6b061] text-xs font-semibold uppercase text-[#11100d]">
                  {(user.email || "?")[0]}
                </span>
                <span className="min-w-0 truncate text-xs text-[#c7c0b3]">
                  {user.email}
                </span>
              </div>
              <button
                type="button"
                onClick={async () => {
                  setOpen(false);
                  await signOut();
                }}
                className="mt-2.5 w-full rounded-full border border-white/15 py-1.5 text-xs font-medium text-[#f4f1ea] transition hover:border-white/35 hover:bg-white/5"
              >
                Sign out
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
