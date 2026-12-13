export type BookingRecord = {
  id: number;
  user_id: number;
  event_id: number;
  tickets: number;
  total_price: string;
  booked_at: string;
  status: "confirmed" | "cancelled";
};

export type UpcomingEvent = {
  id: number;
  event_code: string;
  name: string;
  venue: string;
  category: string;
  starts_at: string;
  ticket_price: string;
  seats_available: number;
  created_at: string;
};

export class ApiRequestError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
  }
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

async function readResponse<T>(response: Response): Promise<T> {
  const payload: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const detail =
      typeof payload === "object" && payload !== null && "detail" in payload
        ? payload.detail
        : null;

    if (typeof detail === "string") {
      throw new ApiRequestError(detail, response.status);
    }

    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) => {
          if (
            typeof item === "object" &&
            item !== null &&
            "msg" in item &&
            typeof item.msg === "string"
          ) {
            return item.msg;
          }
          return null;
        })
        .filter((message): message is string => Boolean(message));

      if (messages.length > 0) {
        throw new ApiRequestError(messages.join(" "), response.status);
      }
    }

    throw new ApiRequestError(
      `The request failed (${response.status}). Please try again.`,
      response.status,
    );
  }

  return payload as T;
}

async function authenticatedRequest<T>(
  path: string,
  accessToken: string,
  method: "GET" | "POST" = "GET",
  body?: Record<string, number>,
): Promise<T> {
  let response: Response;

  const headers: Record<string, string> = {
    Authorization: `Bearer ${accessToken}`,
  };
  if (body) {
    headers["Content-Type"] = "application/json";
  }

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      ...(body ? { body: JSON.stringify(body) } : {}),
    });
  } catch {
    throw new Error("Could not reach the API. Check that the backend is running.");
  }

  return readResponse<T>(response);
}

export function getMyBookings(accessToken: string) {
  return authenticatedRequest<BookingRecord[]>("/api/bookings/me", accessToken);
}

export function getUpcomingEvents(accessToken: string) {
  return authenticatedRequest<UpcomingEvent[]>(
    "/api/events?skip=0&limit=100",
    accessToken,
  );
}

export function cancelMyBooking(accessToken: string, bookingId: number) {
  return authenticatedRequest<BookingRecord>(
    `/api/bookings/${bookingId}/cancel`,
    accessToken,
    "POST",
  );
}

export function createEventBooking(
  accessToken: string,
  eventId: number,
  tickets: number,
) {
  return authenticatedRequest<BookingRecord>(
    `/api/events/${eventId}/book`,
    accessToken,
    "POST",
    { tickets },
  );
}
