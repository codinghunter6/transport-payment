export interface RouteSearchResult {
  schedule_id: string;
  route_id: string;
  origin: string;
  destination: string;
  departure_at: string;
  arrival_at: string;
  vehicle_type: string;
  available_seats: number;
  total_seats: number;
  base_price: string;
  currency: string;
}

export interface Booking {
  id: string;
  status: BookingStatus;
  seat_number: string;
  total_amount: string | null;
  platform_fee: string | null;
  operator_amount: string | null;
  tax_amount: string | null;
  currency: string;
  route_description: string | null;
}

export type BookingStatus =
  | "DRAFT"
  | "SEAT_LOCKED"
  | "PAYMENT_PENDING"
  | "PAYMENT_FAILED"
  | "CONFIRMED"
  | "COMPLETED"
  | "CANCELLED"
  | "REFUNDED";

export interface SearchParams {
  origin: string;
  destination: string;
  departure_date: string;
}
