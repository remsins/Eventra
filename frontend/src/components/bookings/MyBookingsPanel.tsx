import { useEffect, useState } from "react";
import {
  ApiRequestError,
  cancelMyBooking,
  getMyBookings,
  getBookingTicket,
  getUpcomingEvents,
  type BookingRecord,
  type BookingTicketRecord,
  type UpcomingEvent,
} from "../../lib/bookingsApi";

type MyBookingsPanelProps = {
  accessToken: string;
  onSessionExpired: () => void;
  onDiscover: () => void;
};

function formatDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function formatPrice(value: string) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) {
    return value;
  }

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(amount);
}

function MyBookingsPanel({
  accessToken,
  onSessionExpired,
  onDiscover,
}: MyBookingsPanelProps) {
  const [bookings, setBookings] = useState<BookingRecord[]>([]);
  const [events, setEvents] = useState<UpcomingEvent[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [busyBookingId, setBusyBookingId] = useState<number | null>(null);
  const [refreshVersion, setRefreshVersion] = useState(0);
  const [ticket, setTicket] = useState<BookingTicketRecord | null>(null);
  const [loadingTicketId, setLoadingTicketId] = useState<number | null>(null);

  useEffect(() => {
    let isCurrent = true;

    async function loadBookings() {
      setIsLoading(true);
      setLoadError(null);
      setActionError(null);

      try {
        const [bookingRecords, upcomingEvents] = await Promise.all([
          getMyBookings(accessToken),
          getUpcomingEvents(accessToken).catch(() => [] as UpcomingEvent[]),
        ]);

        if (isCurrent) {
          setBookings(bookingRecords);
          setEvents(upcomingEvents);
        }
      } catch (error) {
        if (!isCurrent) return;

        if (error instanceof ApiRequestError && error.status === 401) {
          setLoadError("Your session has expired. Please log in again.");
        } else {
          setLoadError(
            error instanceof Error ? error.message : "Could not load your bookings.",
          );
        }
      } finally {
        if (isCurrent) {
          setIsLoading(false);
        }
      }
    }

    void loadBookings();

    return () => {
      isCurrent = false;
    };
  }, [accessToken, refreshVersion]);

  const eventsById = new Map(events.map((event) => [event.id, event]));

  async function handleViewTicket(booking: BookingRecord) {
    setLoadingTicketId(booking.id);
    setActionError(null);
    setTicket(null);

    try {
      const details = await getBookingTicket(accessToken, booking.id);
      setTicket(details);
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 401) {
        onSessionExpired();
        return;
      }

      setActionError(
        error instanceof Error ? error.message : "Could not load this ticket.",
      );
    } finally {
      setLoadingTicketId(null);
    }
  }

  function closeTicket() {
    setTicket(null);
  }

  async function handleCancel(booking: BookingRecord) {
    const event = eventsById.get(booking.event_id);
    const eventDescription = event?.name ?? `event #${booking.event_id}`;
    const confirmed = window.confirm(
      `Cancel booking #${booking.id} for ${eventDescription}? This will restore the reserved seats.`,
    );
    if (!confirmed) return;

    setBusyBookingId(booking.id);
    setActionError(null);
    setFeedback(null);

    try {
      const updatedBooking = await cancelMyBooking(accessToken, booking.id);
      setBookings((current) =>
        current.map((item) =>
          item.id === updatedBooking.id ? updatedBooking : item,
        ),
      );
      setFeedback(`Booking #${booking.id} has been cancelled successfully.`);
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 401) {
        onSessionExpired();
        return;
      }

      setActionError(
        error instanceof Error ? error.message : "Could not cancel this booking.",
      );
    } finally {
      setBusyBookingId(null);
    }
  }

  return (
    <section className="my-bookings-section" aria-labelledby="my-bookings-title">
      <div className="bookings-heading">
        <div>
          <p className="section-eyebrow">ALL YOUR PLANS, IN ONE PLACE</p>
          <h1 id="my-bookings-title" className="bookings-title">
            My <span className="gradient-heading">Bookings.</span>
          </h1>
          <p className="bookings-description">
            Keep track of your reservations and manage your upcoming experiences.
          </p>
        </div>
        <button
          className="bookings-refresh"
          type="button"
          onClick={() => setRefreshVersion((version) => version + 1)}
          disabled={isLoading}
        >
          <span aria-hidden="true">↻</span> Refresh
        </button>
      </div>

      {loadError && (
        <div className="bookings-alert" role="alert">
          <p>{loadError}</p>
          {loadError.includes("session has expired") ? (
            <button type="button" onClick={onSessionExpired}>
              Log in again
            </button>
          ) : (
            <button type="button" onClick={() => setRefreshVersion((v) => v + 1)}>
              Try again
            </button>
          )}
        </div>
      )}

      {actionError && (
        <div className="bookings-alert" role="alert">
          <p>{actionError}</p>
          <button type="button" onClick={() => setActionError(null)}>
            Dismiss
          </button>
        </div>
      )}

      {feedback && (
        <p className="bookings-feedback" role="status">
          {feedback}
        </p>
      )}

      {isLoading ? (
        <div className="bookings-loading" role="status" aria-live="polite">
          <span className="bookings-spinner" aria-hidden="true" />
          Loading your bookings...
        </div>
      ) : !loadError && bookings.length === 0 ? (
        <div className="bookings-empty">
          <span className="bookings-empty-mark" aria-hidden="true">✦</span>
          <h2>No bookings yet</h2>
          <p>Your reservations will show up here once you book your first event.</p>
          <button type="button" onClick={onDiscover}>
            Explore events <span aria-hidden="true">↗</span>
          </button>
        </div>
      ) : (
        <div className="booking-list" aria-label="Your booking history">
          {bookings.map((booking) => {
            const event = eventsById.get(booking.event_id);
            const isCancelled = booking.status === "cancelled";
            const isBusy = busyBookingId === booking.id;

            return (
              <article className="booking-card" key={booking.id}>
                <div className="booking-card-top">
                  <div>
                    <p className="booking-reference">BOOKING #{booking.id}</p>
                    <h2>{event?.name ?? `Event #${booking.event_id}`}</h2>
                    {event && (
                      <p className="booking-event-subtitle">
                        {event.category} <span aria-hidden="true">·</span> {event.venue}
                      </p>
                    )}
                  </div>
                  <span
                    className={`booking-status ${isCancelled ? "is-cancelled" : "is-confirmed"}`}
                  >
                    {booking.status}
                  </span>
                </div>

                <div className="booking-details-grid">
                  <div className="booking-detail">
                    <span>Tickets</span>
                    <strong>{booking.tickets}</strong>
                  </div>
                  <div className="booking-detail">
                    <span>Total price</span>
                    <strong>{formatPrice(booking.total_price)}</strong>
                  </div>
                  <div className="booking-detail">
                    <span>Booked on</span>
                    <strong>{formatDate(booking.booked_at)}</strong>
                  </div>
                  <div className="booking-detail">
                    <span>Event date</span>
                    <strong>{event ? formatDate(event.starts_at) : "Event details unavailable"}</strong>
                  </div>
                </div>

                {!isCancelled && (
                  <div className="booking-card-footer">
                    <p>Ticket available for this confirmed booking.</p>
                    <div className="booking-card-actions">
                      <button
                        className="booking-ticket-button"
                        type="button"
                        disabled={loadingTicketId === booking.id}
                        onClick={() => void handleViewTicket(booking)}
                      >
                        {loadingTicketId === booking.id ? "Loading ticket..." : "View ticket"}
                      </button>
                      <button
                        className="booking-cancel-button"
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleCancel(booking)}
                      >
                        {isBusy ? "Cancelling..." : "Cancel booking"}
                      </button>
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}

      {ticket && (
        <div className="booking-modal-backdrop ticket-backdrop">
          <section
            className="booking-ticket-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="booking-ticket-title"
          >
            <button
              type="button"
              className="booking-modal-close"
              onClick={closeTicket}
              aria-label="Close ticket"
            >
              ×
            </button>

            <div className="booking-ticket-header">
              <div>
                <p className="booking-modal-eyebrow">YOUR EVENT PASS</p>
                <h2 id="booking-ticket-title">{ticket.event.name}</h2>
                <p>{ticket.event.category} · {ticket.event.venue}</p>
              </div>
              <span className="booking-status is-confirmed">Confirmed</span>
            </div>

            <div className="booking-ticket-reference">
              <span>BOOKING REFERENCE</span>
              <strong>#{ticket.booking.id}</strong>
              <small>{ticket.event.event_code}</small>
            </div>

            <div className="booking-ticket-details">
              <div>
                <span>EVENT DATE &amp; TIME</span>
                <strong>{formatDate(ticket.event.starts_at)}</strong>
              </div>
              <div>
                <span>VENUE</span>
                <strong>{ticket.event.venue}</strong>
              </div>
              <div>
                <span>TICKETS</span>
                <strong>{ticket.booking.tickets}</strong>
              </div>
              <div>
                <span>BOOKED ON</span>
                <strong>{formatDate(ticket.booking.booked_at)}</strong>
              </div>
              <div className="booking-ticket-total">
                <span>BOOKING TOTAL</span>
                <strong>{formatPrice(ticket.booking.total_price)}</strong>
              </div>
            </div>

            <p className="booking-ticket-print-note">
              Keep this booking confirmation available for your event.
            </p>

            <div className="booking-ticket-actions ticket-modal-actions">
              <button
                type="button"
                className="booking-modal-secondary"
                onClick={closeTicket}
              >
                Close
              </button>
              <button
                type="button"
                className="booking-modal-primary"
                onClick={() => window.print()}
              >
                Print / Save as PDF
              </button>
            </div>
          </section>
        </div>
      )}

      <p className="bookings-footnote">
        Booking totals reflect the ticket price captured when each reservation was made.
      </p>
    </section>
  );
}

export default MyBookingsPanel;
