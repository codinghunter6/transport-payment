import axios from "axios";
import type { Booking, RouteSearchResult, SearchParams } from "../types";

const client = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

// ------------------------------------------------------------------
// Routes
// ------------------------------------------------------------------

export async function searchRoutes(params: SearchParams): Promise<RouteSearchResult[]> {
  const { data } = await client.get<RouteSearchResult[]>("/routes/search", { params });
  return data;
}

// ------------------------------------------------------------------
// Bookings
// ------------------------------------------------------------------

export async function createBooking(
  passengerId: string,
  scheduleId: string,
  seatNumber: string
): Promise<Booking> {
  const { data } = await client.post<Booking>("/bookings/", {
    passenger_id: passengerId,
    schedule_id: scheduleId,
    seat_number: seatNumber,
  });
  return data;
}

export async function lockSeat(bookingId: string): Promise<Booking> {
  const { data } = await client.post<Booking>(`/bookings/${bookingId}/lock`);
  return data;
}

export async function createPaymentSession(bookingId: string): Promise<string> {
  const { data } = await client.post<{ checkout_url: string }>(
    `/bookings/${bookingId}/payment-session`
  );
  return data.checkout_url;
}

export async function getBooking(bookingId: string): Promise<Booking> {
  const { data } = await client.get<Booking>(`/bookings/${bookingId}`);
  return data;
}

export async function cancelBooking(bookingId: string): Promise<Booking> {
  const { data } = await client.post<Booking>(`/bookings/${bookingId}/cancel`);
  return data;
}
