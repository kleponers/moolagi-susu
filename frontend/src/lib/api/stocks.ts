import { apiFetch, USE_MOCK } from "./client";
import {
  mockGetStockHistory,
  mockSaveClosingStock,
} from "./mock/stocks.mock";
import type {
  ClosingStockRequest,
  ClosingStockResponse,
  StockHistoryResponse,
} from "@/types/api";

export interface StockHistoryParams {
  ingredient_id?: string;
  date_from?: string;
  date_to?: string;
  limit?: number;
}

export function saveClosingStock(
  payload: ClosingStockRequest,
  token: string,
): Promise<ClosingStockResponse> {
  if (USE_MOCK) return mockSaveClosingStock(payload);

  return apiFetch<ClosingStockResponse>("/stocks/closing", {
    method: "POST",
    body: JSON.stringify(payload),
    token,
  });
}

export function getStockHistory(
  token: string,
  params: StockHistoryParams = {},
): Promise<StockHistoryResponse> {
  if (USE_MOCK) return mockGetStockHistory(params);

  const search = new URLSearchParams();
  if (params.ingredient_id) search.set("ingredient_id", params.ingredient_id);
  if (params.date_from) search.set("date_from", params.date_from);
  if (params.date_to) search.set("date_to", params.date_to);
  if (params.limit) search.set("limit", String(params.limit));

  const qs = search.toString();
  return apiFetch<StockHistoryResponse>(
    `/stocks/history${qs ? `?${qs}` : ""}`,
    {
      method: "GET",
      token,
    },
  );
}
