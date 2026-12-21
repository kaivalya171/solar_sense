import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ChatDrawer } from "./components/advisor/ChatDrawer";
import { Header, useServiceStatus } from "./components/Header";
import { Advisor } from "./pages/Advisor";
import { Assumptions } from "./pages/Assumptions";
import { Impact } from "./pages/Impact";
import { Onboard } from "./pages/Onboard";
import { PlanPage } from "./pages/Plan";
import { Reality } from "./pages/Reality";
import { Tariff } from "./pages/Tariff";
import { Tomorrow } from "./pages/Tomorrow";
import { SiteProvider } from "./state/SiteContext";
import { ThemeProvider } from "./state/ThemeContext";

function Shell() {
  const location = useLocation();
  const [status] = useServiceStatus();
  const aiDown = status.state === "ready" ? !status.data.llm_available : status.state === "failed";
  const page = location.pathname.replace(/^\//, "") || "onboard";
  return (
    <div className="ss-shell">
      <Header status={status} />
      <main className="ss-main">
        <Routes>
          <Route path="/" element={<Navigate to="/onboard" replace />} />
          <Route path="/onboard" element={<Onboard aiDown={aiDown} />} />
          <Route path="/tariff" element={<Tariff aiDown={aiDown} />} />
          <Route path="/reality" element={<Reality />} />
          <Route path="/tomorrow" element={<Tomorrow />} />
          <Route path="/plan" element={<PlanPage />} />
          <Route path="/advisor" element={<Advisor disabled={aiDown} />} />
          <Route path="/impact" element={<Impact />} />
          <Route path="/assumptions" element={<Assumptions />} />
        </Routes>
      </main>
      {page !== "advisor" && <ChatDrawer page={page} disabled={aiDown} />}
    </div>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <SiteProvider>
        <Shell />
      </SiteProvider>
    </ThemeProvider>
  );
}
