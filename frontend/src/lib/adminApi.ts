import type { UpcomingEvent } from "./bookingsApi";

export type EventMutation = {
  event_code: string;
  name: string;
  venue: string;
  category: string;
  starts_at: string;
  ticket_price: string;
  seats_available: number;
};

export class AdminApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "AdminApiError";
    this.status = status;
  }
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

async function adminRequest<T>(
  path: string,
  accessToken: string,
  method: "GET" | "POST" | "PUT" | "DELETE",
  body?: Record<string, string | number>,
): Promise<T> {
  const headers: Record<string, string> = { Authorization: "Bearer " + accessToken };
  if (body) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(API_BASE_URL + path, {
      method,
      headers,
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
  } catch {
    throw new Error("Could not reach the API. Check that the backend is running.");
  }

  if (response.status === 204) return undefined as T;
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      typeof payload === "object" && payload !== null && "detail" in payload
        ? payload.detail
        : null;
    throw new AdminApiError(
      typeof detail === "string" ? detail : "The request failed (" + response.status + ").",
      response.status,
    );
  }
  return payload as T;
}

export function getAdminEvents(accessToken: string) {
  return adminRequest<UpcomingEvent[]>("/api/events?skip=0&limit=100", accessToken, "GET");
}

export function createAdminEvent(accessToken: string, event: EventMutation) {
  return adminRequest<UpcomingEvent>("/api/events", accessToken, "POST", event);
}

export function updateAdminEvent(accessToken: string, eventId: number, event: EventMutation) {
  return adminRequest<UpcomingEvent>("/api/events/" + eventId, accessToken, "PUT", event);
}

export function deleteAdminEvent(accessToken: string, eventId: number) {
  return adminRequest<void>("/api/events/" + eventId, accessToken, "DELETE");
}

export function addAdminEventSeats(accessToken: string, eventId: number, seats: number) {
  return adminRequest<UpcomingEvent>(
    "/api/events/" + eventId + "/add-seats",
    accessToken,
    "POST",
    { seats },
  );
}


export type AdminEventSalesItem = {
  event_id: number;
  event_code: string;
  name: string;
  starts_at: string;
  ticket_price: string;
  seats_available: number;
  confirmed_bookings: number;
  cancelled_bookings: number;
  tickets_sold: number;
  revenue: string;
};

export type AdminSalesSummary = {
  total_events: number;
  confirmed_bookings: number;
  cancelled_bookings: number;
  tickets_sold: number;
  revenue: string;
  events: AdminEventSalesItem[];
};

export function getAdminSalesSummary(accessToken: string) {
  return adminRequest<AdminSalesSummary>(
    "/api/events/admin/sales-summary",
    accessToken,
    "GET",
  );
}


export type AdminBookingRecord = {
  id: number;
  attendee_email: string;
  event_id: number;
  event_code: string;
  event_name: string;
  event_starts_at: string;
  tickets: number;
  total_price: string;
  booked_at: string;
  status: "confirmed" | "cancelled";
};

export type AdminBookingPage = {
  items: AdminBookingRecord[];
  total: number;
  skip: number;
  limit: number;
};

export type AdminBookingFilters = {
  skip: number;
  limit: number;
  bookingStatus: "confirmed" | "cancelled" | "all";
  eventId: string;
};

export function getAdminBookings(
  accessToken: string,
  filters: AdminBookingFilters,
) {
  const params = new URLSearchParams({
    skip: String(filters.skip),
    limit: String(filters.limit),
  });

  if (filters.bookingStatus !== "all") {
    params.set("booking_status", filters.bookingStatus);
  }
  if (filters.eventId !== "all") {
    params.set("event_id", filters.eventId);
  }

  return adminRequest<AdminBookingPage>(
    "/api/bookings/admin?" + params.toString(),
    accessToken,
    "GET",
  );
}
