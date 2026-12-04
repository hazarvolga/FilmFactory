export const duration = 1;
export async function init(ctx) {}
export function renderAt(t) { const a = new Date(0); const b = new Date(Date.UTC(2026, 0, 1) + t * 1000); return a.getTime() + b.getTime(); }
