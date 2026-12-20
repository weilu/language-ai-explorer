import { useEffect, useRef, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router";

import type { Manifest } from "../data/types";
import { FixtureBanner } from "./FixtureBanner";

const NAV = [
  { to: "/", label: "Overview", end: true },
  { to: "/countries", label: "Countries and regions", end: false },
  { to: "/languages", label: "Languages", end: false },
  { to: "/methodology", label: "Methodology", end: false },
];

export function Layout({ manifest, search, children }: { manifest: Manifest; search?: ReactNode; children: ReactNode }) {
  const location = useLocation();
  const main = useRef<HTMLElement>(null);

  const previousPath = useRef(location.pathname);

  // Move focus to the new page's heading so keyboard and screen-reader users
  // land on the content after navigation; on first load focus stays at the top.
  // Comparing paths (not a first-run flag) survives StrictMode's effect replay.
  useEffect(() => {
    if (previousPath.current === location.pathname) return;
    previousPath.current = location.pathname;
    main.current?.querySelector<HTMLElement>("h1")?.focus();
  }, [location.pathname]);

  return (
    <>
      {manifest.mode === "fixture" && <FixtureBanner />}
      <header className="site-header">
        <div className="site-header__inner">
          <NavLink to="/" className="site-title">Language AI Resource Explorer</NavLink>
          <nav className="site-nav" aria-label="Main">
            {NAV.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end}>{item.label}</NavLink>
            ))}
          </nav>
          {search && <div className="site-header__search">{search}</div>}
        </div>
      </header>
      <main ref={main} className="page">{children}</main>
      <footer className="site-footer">
        <div className="site-footer__inner">
          <span>Data release <span className="num">{manifest.release_id}</span></span>
          <NavLink to="/methodology">Data sources and methodology</NavLink>
        </div>
      </footer>
    </>
  );
}
