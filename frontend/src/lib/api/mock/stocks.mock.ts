import { ApiError } from "../client";
import type { StockHistoryParams } from "../stocks";
import type {
  ClosingStockRecord,
  ClosingStockRequest,
  ClosingStockResponse,
  StockHistoryResponse,
} from "@/types/api";

const sleep = (ms: number) =>
  new Promise((resolve) => setTimeout(resolve, ms));

const mockHistoryStore: ClosingStockRecord[] = [
  {
    id: "MOCK-HIST-1",
    log_date: "2026-12-02",
    ingredient_id: "ING-ESKRIM",
    ingredient_name: "Es Krim Vanila (1 ember = 8L)",
    unit: "ember",
    closing_stock: 2,
    restock_qty: 0,
    is_stockout_day: false,
    recorded_by: "karyawan",
    created_at: "2026-12-02T14:15:00Z",
  },
  {
    id: "MOCK-HIST-2",
    log_date: "2026-12-02",
    ingredient_id: "ING-SUSU",
    ingredient_name: "Susu Pasteurisasi",
    unit: "liter",
    closing_stock: 28,
    restock_qty: 0,
    is_stockout_day: false,
    recorded_by: "karyawan",
    created_at: "2026-12-02T14:15:00Z",
  },
];

export async function mockSaveClosingStock(
  payload: ClosingStockRequest,
): Promise<ClosingStockResponse> {
  await sleep(500);

  if (!payload.items.length) {
    throw new ApiError(
      422,
      "VALIDATION_ERROR",
      "Minimal satu bahan harus diisi.",
    );
  }

  for (const item of payload.items) {
    if (
      item.closing_stock === null ||
      item.closing_stock === undefined ||
      !Number.isFinite(item.closing_stock) ||
      item.closing_stock < 0
    ) {
      throw new ApiError(
        422,
        "VALIDATION_ERROR",
        "Stok akhir harus berupa angka nol atau lebih.",
      );
    }
  }

  const records: ClosingStockRecord[] = payload.items.map((item, index) => ({
    ...item,
    id: `MOCK-STOCK-${Date.now()}-${index}`,
    log_date: payload.log_date,
    ingredient_name: item.ingredient_id,
    unit: "unit",
    restock_qty: item.restock_qty ?? 0,
    is_stockout_day: item.is_stockout_day ?? item.closing_stock === 0,
    recorded_by: "karyawan",
    created_at: new Date().toISOString(),
  }));

  mockHistoryStore.unshift(...records);

  return {
    message: "Stok closing berhasil disimpan.",
    log_date: payload.log_date,
    saved_count: records.length,
    records,
  };
}

export async function mockGetStockHistory(
  params: StockHistoryParams = {},
): Promise<StockHistoryResponse> {
  await sleep(300);

  let items = [...mockHistoryStore];
  if (params.ingredient_id) {
    items = items.filter((r) => r.ingredient_id === params.ingredient_id);
  }
  if (params.date_from) {
    items = items.filter((r) => r.log_date >= params.date_from!);
  }
  if (params.date_to) {
    items = items.filter((r) => r.log_date <= params.date_to!);
  }
  if (params.limit) {
    items = items.slice(0, params.limit);
  }

  return { items, total: items.length };
}
