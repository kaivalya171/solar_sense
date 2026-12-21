import { Navigate, Route, Routes } from "react-router-dom";
import { Header, PAGES } from "./components/Header";
import { SiteProvider } from "./state/SiteContext";

function Placeholder({ title }: { title: string }) {
  return (
    <section>
      <h1 className="text-2xl font-semibold">{title}</h1>
    </section>
  );
}

export function App() {
  return (
    <SiteProvider>
      <div className="min-h-screen">
        <Header />
        <main className="mx-auto max-w-7xl px-6 py-6">
          <Routes>
            <Route path="/" element={<Navigate to="/onboard" replace />} />
            {PAGES.map((p) => (
              <Route key={p.path} path={p.path} element={<Placeholder title={p.label} />} />
            ))}
          </Routes>
        </main>
      </div>
    </SiteProvider>
  );
}
