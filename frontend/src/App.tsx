import { lazy, Suspense } from "react";
import { Route, Routes, useLocation } from "react-router-dom";
import { ChatDrawer } from "./components/advisor/ChatDrawer";
import { LoadingCard } from "./components/common";
import { Header, useServiceStatus } from "./components/Header";
import { SiteProvider } from "./state/SiteContext";

const Home = lazy(() => import("./pages/Home").then((m) => ({ default: m.Home })));
const Advisor = lazy(() => import("./pages/Advisor").then((m) => ({ default: m.Advisor })));
const Assumptions = lazy(() => import("./pages/Assumptions").then((m) => ({ default: m.Assumptions })));
const Impact = lazy(() => import("./pages/Impact").then((m) => ({ default: m.Impact })));
const Onboard = lazy(() => import("./pages/Onboard").then((m) => ({ default: m.Onboard })));
const PlanPage = lazy(() => import("./pages/Plan").then((m) => ({ default: m.PlanPage })));
const Reality = lazy(() => import("./pages/Reality").then((m) => ({ default: m.Reality })));
const Tariff = lazy(() => import("./pages/Tariff").then((m) => ({ default: m.Tariff })));
const Tomorrow = lazy(() => import("./pages/Tomorrow").then((m) => ({ default: m.Tomorrow })));

function Shell() {
  const location = useLocation();
  const [status] = useServiceStatus();
  const aiDown = status.state === "ready" ? !status.data.llm_available : status.state === "failed";
  const page = location.pathname.replace(/^\//, "") || "plan";
  return (
    <div className="ss-shell">
      <Header status={status} />
      <div className="ss-content-col">
        <main className="ss-main">
          <Suspense fallback={<LoadingCard />}>
            <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/onboard" element={<Onboard aiDown={aiDown} />} />
              <Route path="/tariff" element={<Tariff aiDown={aiDown} />} />
              <Route path="/reality" element={<Reality />} />
              <Route path="/tomorrow" element={<Tomorrow />} />
              <Route path="/plan" element={<PlanPage />} />
              <Route path="/advisor" element={<Advisor disabled={aiDown} />} />
              <Route path="/impact" element={<Impact />} />
              <Route path="/assumptions" element={<Assumptions />} />
            </Routes>
          </Suspense>
        </main>
      </div>
      {page !== "advisor" && <ChatDrawer page={page} disabled={aiDown} />}
    </div>
  );
}

export function App() {
  return (
    <SiteProvider>
      <Shell />
    </SiteProvider>
  );
}
