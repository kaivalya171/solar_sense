import { Navigate, Route, Routes } from "react-router-dom";
import { Header } from "./components/Header";
import { PageHeader } from "./components/common";
import { Assumptions } from "./pages/Assumptions";
import { Impact } from "./pages/Impact";
import { Onboard } from "./pages/Onboard";
import { PlanPage } from "./pages/Plan";
import { Reality } from "./pages/Reality";
import { Tariff } from "./pages/Tariff";
import { Tomorrow } from "./pages/Tomorrow";
import { SiteProvider } from "./state/SiteContext";

function AdvisorPlaceholder() {
  return <PageHeader title="Advisor" />;
}

export function App() {
  return (
    <SiteProvider>
      <div className="min-h-screen">
        <Header />
        <main className="mx-auto max-w-7xl px-6 py-6">
          <Routes>
            <Route path="/" element={<Navigate to="/onboard" replace />} />
            <Route path="/onboard" element={<Onboard />} />
            <Route path="/tariff" element={<Tariff />} />
            <Route path="/reality" element={<Reality />} />
            <Route path="/tomorrow" element={<Tomorrow />} />
            <Route path="/plan" element={<PlanPage />} />
            <Route path="/advisor" element={<AdvisorPlaceholder />} />
            <Route path="/impact" element={<Impact />} />
            <Route path="/assumptions" element={<Assumptions />} />
          </Routes>
        </main>
      </div>
    </SiteProvider>
  );
}
