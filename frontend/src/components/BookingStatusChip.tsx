import { Chip } from "@mui/material";
import type { BookingStatus } from "../types";

const STATUS_CONFIG: Record<BookingStatus, { label: string; color: "success" | "warning" | "error" | "info" | "default" }> = {
  DRAFT: { label: "Draft", color: "default" },
  SEAT_LOCKED: { label: "Seat Locked", color: "info" },
  PAYMENT_PENDING: { label: "Awaiting Payment", color: "warning" },
  PAYMENT_FAILED: { label: "Payment Failed", color: "error" },
  CONFIRMED: { label: "Confirmed", color: "success" },
  COMPLETED: { label: "Completed", color: "success" },
  CANCELLED: { label: "Cancelled", color: "error" },
  REFUNDED: { label: "Refunded", color: "warning" },
};

export default function BookingStatusChip({ status }: { status: BookingStatus }) {
  const cfg = STATUS_CONFIG[status] ?? { label: status, color: "default" };
  return <Chip label={cfg.label} color={cfg.color} size="small" sx={{ fontWeight: 600 }} />;
}
