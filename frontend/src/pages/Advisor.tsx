import { Chat } from "../components/advisor/Chat";
import { Card, PageHeader } from "../components/common";

export function Advisor({ disabled }: { disabled: boolean }) {
  return (
    <div className="space-y-5">
      <PageHeader
        title="Solar Advisor"
        subtitle="Ask about scheduling, usage and bills, planning, or using rooftop solar well. Every figure comes from SolarSense's calculations, and plan changes need your approval."
      />
      <Card>
        <Chat page="advisor" disabled={disabled} />
      </Card>
    </div>
  );
}
