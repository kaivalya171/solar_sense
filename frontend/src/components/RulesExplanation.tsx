import { api } from "../api/client";
import { useApi } from "../api/useApi";
import { Card, Loaded } from "./common";

export function RulesExplanation({ siteId, disabled }: { siteId: string; disabled: boolean }) {
  const [text, retry] = useApi(() => (disabled ? Promise.resolve({ ok: true as const, data: null })
    : api.post<{ text: string; status: string }>("/tariff/explain", { site_id: siteId })), [siteId, disabled]);
  return (
    <Card title="In plain words">
      {disabled ? (
        <p className="text-sm text-amber-900" role="status">AI explanations are unavailable right now. The rule table and bill below are calculated without AI.</p>
      ) : (
        <Loaded data={text} action="Explaining the tariff" retry={retry}>
          {(t) => <p className="text-sm text-slate-700">{t?.text}</p>}
        </Loaded>
      )}
    </Card>
  );
}
