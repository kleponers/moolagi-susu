import { apiFetch } from "./client";
import type { RopAlertsResponse } from "@/types/api";

export function getRopAlerts(token: string): Promise<RopAlertsResponse> {
  return apiFetch<RopAlertsResponse>("/rop/alerts", { method: "GET", token });
}
