import { Outlet, useLocation } from "react-router-dom";
import { useEffect } from "react";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { Telemetry } from "./Telemetry";

export function AppShell() {
  const { pathname } = useLocation();

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [pathname]);

  return (
    <div className="app">
      <Sidebar />
      <div className="main">
        <Topbar />
        <Telemetry />
        <main className="content">
          <section className="view active" key={pathname}>
            <Outlet />
          </section>
        </main>
      </div>
    </div>
  );
}
