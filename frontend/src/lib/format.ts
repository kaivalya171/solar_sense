const inrFmt = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const numFmt = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });

export const inr = (v: number): string => `₹${inrFmt.format(Math.round(v))}`;
export const num = (v: number, digits = 1): string =>
  new Intl.NumberFormat("en-IN", { maximumFractionDigits: digits }).format(v);
export const kwh = (v: number): string => `${numFmt.format(v)} kWh`;
export const hour = (h: number): string => `${String(h % 24).padStart(2, "0")}:00`;
export const pct = (v: number): string => `${Math.round(v * 100)}%`;
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
