import { useEffect, useState } from "react";
import {
  ApiRequestError,
  createEventBooking,
  searchUpcomingEvents,
  type BookingRecord,
  type UpcomingEvent,
} from "../../lib/bookingsApi";

type LiveEventsSectionProps = {
  isAuthenticated: boolean;
  accessToken: string;
  onRequestLogin: () => void;
  onSessionExpired: () => void;
  onViewBookings: () => void;
};

type BookingReview = {
  event: UpcomingEvent;
  tickets: number;
};

function formatEventDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;

  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function formatRupees(value: number | string) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "—";

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(amount);
}

function EventBookingCard({
  event,
  onReview,
}: {
  event: UpcomingEvent;
  onReview: (event: UpcomingEvent, tickets: number) => void;
}) {
  const [ticketInput, setTicketInput] = useState("1");
  const ticketCount = Number(ticketInput);
  const isQuantityValid =
    Number.isInteger(ticketCount) &&
    ticketCount >= 1 &&
    ticketCount <= event.seats_available;
  const isSoldOut = event.seats_available === 0;
  const total = Number(event.ticket_price) * (isQuantityValid ? ticketCount : 0);

  return (
    <article className="live-event-card">
      <div className="live-event-card-art" aria-hidden="true">
        <span className="live-event-art-orbit live-event-art-orbit-one" />
        <span className="live-event-art-orbit live-event-art-orbit-two" />
        <span className="live-event-art-star">✦</span>
        <span className="live-event-art-code">{event.event_code}</span>
      </div>

      <div className="live-event-card-content">
        <div className="live-event-card-heading">
          <div>
            <p className="live-event-category">{event.category}</p>
            <h3>{event.name}</h3>
          </div>
          <span className={`live-event-availability${isSoldOut ? " is-sold-out" : ""}`}>
            {isSoldOut ? "Sold out" : `${event.seats_available} left`}
          </span>
        </div>

        <div className="live-event-meta">
          <p>
            <span aria-hidden="true">◷</span>
            {formatEventDate(event.starts_at)}
          </p>
          <p>
            <span aria-hidden="true">⌖</span>
            {event.venue}
          </p>
        </div>

        <div className="live-event-card-footer">
          <div className="live-event-price">
            <span>PRICE PER TICKET</span>
            <strong>{formatRupees(event.ticket_price)}</strong>
          </div>
          <div className="live-event-quantity">
            <label htmlFor={`tickets-${event.id}`}>Tickets</label>
            <input
              id={`tickets-${event.id}`}
              type="number"
              min={1}
              max={event.seats_available}
              step={1}
              value={ticketInput}
              disabled={isSoldOut}
              onChange={(changeEvent) => setTicketInput(changeEvent.target.value)}
              aria-describedby={`ticket-help-${event.id}`}
            />
          </div>
        </div>

        <div className="live-event-action-row">
          <p id={`ticket-help-${event.id}`} className="live-event-total">
            {isQuantityValid ? `Total: ${formatRupees(total)}` : "Choose a valid quantity"}
          </p>
          <button
            className="live-event-review-button"
            type="button"
            disabled={isSoldOut || !isQuantityValid}
            onClick={() => onReview(event, ticketCount)}
          >
            Review booking <span aria-hidden="true">↗</span>
          </button>
        </div>
      </div>
    </article>
  );
}

function LiveEventsSection({
  isAuthenticated,
  accessToken,
  onRequestLogin,
  onSessionExpired,
  onViewBookings,
}: LiveEventsSectionProps) {
  const [events, setEvents] = useState<UpcomingEvent[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [filterError, setFilterError] = useState<string | null>(null);
  const [nameFilter, setNameFilter] = useState("");
  const [venueFilter, setVenueFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [startDateFilter, setStartDateFilter] = useState("");
  const [endDateFilter, setEndDateFilter] = useState("");
  const [minPriceFilter, setMinPriceFilter] = useState("");
  const [maxPriceFilter, setMaxPriceFilter] = useState("");
  const [categoryOptions, setCategoryOptions] = useState<string[]>([]);
  const [refreshVersion, setRefreshVersion] = useState(0);
  const filtersActive = Boolean(
    nameFilter.trim() ||
    venueFilter.trim() ||
    categoryFilter ||
    startDateFilter ||
    endDateFilter ||
    minPriceFilter.trim() ||
    maxPriceFilter.trim()
  );
  const [review, setReview] = useState<BookingReview | null>(null);
  const [confirmation, setConfirmation] = useState<BookingRecord | null>(null);
  const [bookingError, setBookingError] = useState<string | null>(null);
  const [isBooking, setIsBooking] = useState(false);
  const [lastBookingId, setLastBookingId] = useState<number | null>(null);

  useEffect(() => {
    let isCurrent = true;

    if (!isAuthenticated || !accessToken) {
      setEvents([]);
      setCategoryOptions([]);
      setLoadError(null);
      setFilterError(null);
      setIsLoading(false);
      return () => {
        isCurrent = false;
      };
    }

    const minimum = minPriceFilter.trim() ? Number(minPriceFilter) : null;
    const maximum = maxPriceFilter.trim() ? Number(maxPriceFilter) : null;

    if (minimum !== null && maximum !== null && minimum > maximum) {
      setFilterError("Minimum price cannot be greater than maximum price.");
      setIsLoading(false);
      return () => {
        isCurrent = false;
      };
    }

    if (startDateFilter && endDateFilter && startDateFilter > endDateFilter) {
      setFilterError("The start date must be on or before the end date.");
      setIsLoading(false);
      return () => {
        isCurrent = false;
      };
    }

    setFilterError(null);

    const searchTimer = window.setTimeout(async () => {
      setIsLoading(true);
      setLoadError(null);

      try {
        const results = await searchUpcomingEvents(accessToken, {
          name: nameFilter,
          venue: venueFilter,
          category: categoryFilter,
          startDate: startDateFilter,
          endDate: endDateFilter,
          minPrice: minPriceFilter,
          maxPrice: maxPriceFilter,
        });

        if (isCurrent) {
          setEvents(results);

          if (!filtersActive) {
            const uniqueCategories = Array.from(
              new Set(results.map((event) => event.category)),
            ).sort((a, b) => a.localeCompare(b));
            setCategoryOptions(uniqueCategories);
          }
        }
      } catch (error) {
        if (!isCurrent) return;

        if (error instanceof ApiRequestError && error.status === 401) {
          onSessionExpired();
        } else {
          setLoadError(
            error instanceof Error ? error.message : "Could not search upcoming events.",
          );
        }
      } finally {
        if (isCurrent) {
          setIsLoading(false);
        }
      }
    }, filtersActive ? 300 : 0);

    return () => {
      isCurrent = false;
      window.clearTimeout(searchTimer);
    };
  }, [
    accessToken,
    isAuthenticated,
    onSessionExpired,
    refreshVersion,
    nameFilter,
    venueFilter,
    categoryFilter,
    startDateFilter,
    endDateFilter,
    minPriceFilter,
    maxPriceFilter,
    filtersActive,
  ]);

  function openReview(event: UpcomingEvent, tickets: number) {
    setReview({ event, tickets });
    setConfirmation(null);
    setBookingError(null);
  }

  function closeReview() {
    if (isBooking) return;
    setReview(null);
    setConfirmation(null);
    setBookingError(null);
  }

  async function confirmBooking() {
    if (!review || !isAuthenticated || !accessToken || isBooking) return;

    setIsBooking(true);
    setBookingError(null);

    try {
      const booking = await createEventBooking(
        accessToken,
        review.event.id,
        review.tickets,
      );

      setEvents((current) =>
        current.map((event) =>
          event.id === review.event.id
            ? {
                ...event,
                seats_available: Math.max(0, event.seats_available - booking.tickets),
              }
            : event,
        ),
      );
      setLastBookingId(booking.id);
      setConfirmation(booking);
    } catch (error) {
      if (error instanceof ApiRequestError && error.status === 401) {
        closeReview();
        onSessionExpired();
        return;
      }

      if (error instanceof ApiRequestError && error.status === 409) {
        setBookingError(
          "These tickets are no longer available in the requested quantity. Refresh the event list and try again.",
        );
        return;
      }

      setBookingError(
        error instanceof Error ? error.message : "Could not complete this booking.",
      );
    } finally {
      setIsBooking(false);
    }
  }

  return (
    <section className="live-events-section" aria-labelledby="live-events-title">
      <div className="live-events-heading">
        <div>
          <p className="section-eyebrow">REAL-TIME AVAILABILITY</p>
          <h2 id="live-events-title" className="live-events-title">
            Upcoming <span className="gradient-heading">events.</span>
          </h2>
          <p className="live-events-description">
            Explore published events, choose your tickets and reserve your place.
          </p>
        </div>

        {isAuthenticated && (
          <button
            type="button"
            className="live-events-refresh"
            onClick={() => setRefreshVersion((version) => version + 1)}
            disabled={isLoading}
          >
            <span aria-hidden="true">↻</span> Refresh events
          </button>
        )}
      </div>


      {isAuthenticated && (
        <div className="event-filter-panel" aria-label="Filter upcoming events">
          <div className="event-filter-grid">
            <label className="event-filter-field">
              <span>Event name</span>
              <input
                type="search"
                value={nameFilter}
                onChange={(event) => setNameFilter(event.target.value)}
                placeholder="Search event name..."
                maxLength={200}
              />
            </label>

            <label className="event-filter-field">
              <span>Venue</span>
              <input
                type="search"
                value={venueFilter}
                onChange={(event) => setVenueFilter(event.target.value)}
                placeholder="Search venue..."
                maxLength={255}
              />
            </label>

            <label className="event-filter-field">
              <span>Category</span>
              <select
                value={categoryFilter}
                onChange={(event) => setCategoryFilter(event.target.value)}
              >
                <option value="">All categories</option>
                {categoryOptions.map((category) => (
                  <option value={category} key={category}>{category}</option>
                ))}
              </select>
            </label>

            <label className="event-filter-field">
              <span>From date</span>
              <input
                type="date"
                value={startDateFilter}
                onChange={(event) => setStartDateFilter(event.target.value)}
              />
            </label>

            <label className="event-filter-field">
              <span>Until date</span>
              <input
                type="date"
                value={endDateFilter}
                onChange={(event) => setEndDateFilter(event.target.value)}
              />
            </label>

            <label className="event-filter-field">
              <span>Minimum price (₹)</span>
              <input
                type="number"
                min="0"
                step="0.01"
                value={minPriceFilter}
                onChange={(event) => setMinPriceFilter(event.target.value)}
                placeholder="No minimum"
              />
            </label>

            <label className="event-filter-field">
              <span>Maximum price (₹)</span>
              <input
                type="number"
                min="0"
                step="0.01"
                value={maxPriceFilter}
                onChange={(event) => setMaxPriceFilter(event.target.value)}
                placeholder="No maximum"
              />
            </label>

            <div className="event-filter-reset-wrap">
              <button
                type="button"
                className="event-filter-reset"
                disabled={!filtersActive}
                onClick={() => {
                  setNameFilter("");
                  setVenueFilter("");
                  setCategoryFilter("");
                  setStartDateFilter("");
                  setEndDateFilter("");
                  setMinPriceFilter("");
                  setMaxPriceFilter("");
                  setFilterError(null);
                }}
              >
                Reset filters
              </button>
            </div>
          </div>

          {filterError && <p className="event-filter-error" role="alert">{filterError}</p>}
          <p className="event-filter-hint">
            Search and filters are applied to live event data from the server.
          </p>
        </div>
      )}

      {!isAuthenticated ? (
        <div className="live-events-gate">
          <span className="live-events-gate-mark" aria-hidden="true">✦</span>
          <h3>Sign in to explore bookable events</h3>
          <p>Log in to see current availability and reserve tickets for upcoming events.</p>
          <button type="button" onClick={onRequestLogin}>
            Log in to continue <span aria-hidden="true">↗</span>
          </button>
        </div>
      ) : loadError ? (
        <div className="live-events-message is-error" role="alert">
          <p>{loadError}</p>
          <button type="button" onClick={() => setRefreshVersion((version) => version + 1)}>
            Try again
          </button>
        </div>
      ) : isLoading ? (
        <div className="live-events-loading" role="status" aria-live="polite">
          <span className="bookings-spinner" aria-hidden="true" />
          Loading upcoming events...
        </div>
      ) : events.length === 0 ? (
        <div className="live-events-empty">
          <span className="live-events-gate-mark" aria-hidden="true">✦</span>
          <h3>{filtersActive ? "No events match these filters" : "No upcoming events published yet"}</h3>
          <p>
            {filtersActive
              ? "Try changing your search or resetting the filters to see more events."
              : "When an administrator publishes an event, it will appear here with live ticket availability."}
          </p>
          {filtersActive && (
            <button
              type="button"
              className="event-empty-reset"
              onClick={() => {
                setNameFilter("");
                setVenueFilter("");
                setCategoryFilter("");
                setStartDateFilter("");
                setEndDateFilter("");
                setMinPriceFilter("");
                setMaxPriceFilter("");
              }}
            >
              Reset filters
            </button>
          )}
        </div>
      ) : (
        <>
          <p className="live-events-results-count" role="status" aria-live="polite">
            {events.length} {events.length === 1 ? "event" : "events"} found
            {filtersActive ? " with the selected filters" : ""}
          </p>
          <div className="live-events-grid">
            {events.map((event) => (
              <EventBookingCard key={event.id} event={event} onReview={openReview} />
            ))}
          </div>
        </>
      )}

      {review && (
        <div className="booking-modal-backdrop">
          <section
            className="booking-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="booking-modal-title"
          >
            <button
              type="button"
              className="booking-modal-close"
              onClick={closeReview}
              disabled={isBooking}
              aria-label="Close booking review"
            >
              ×
            </button>

            {confirmation ? (
              <div className="booking-confirmation">
                <span className="booking-confirmation-mark" aria-hidden="true">✓</span>
                <p className="booking-modal-eyebrow">RESERVATION CONFIRMED</p>
                <h2 id="booking-modal-title">You’re going!</h2>
                <p className="booking-confirmation-copy">
                  Your tickets have been reserved successfully.
                </p>
                <div className="booking-confirmation-details">
                  <div><span>Booking reference</span><strong>#{confirmation.id}</strong></div>
                  <div><span>Event</span><strong>{review.event.name}</strong></div>
                  <div><span>Tickets</span><strong>{confirmation.tickets}</strong></div>
                  <div><span>Total paid</span><strong>{formatRupees(confirmation.total_price)}</strong></div>
                </div>
                <button
                  type="button"
                  className="booking-modal-primary"
                  onClick={onViewBookings}
                >
                  View my bookings <span aria-hidden="true">↗</span>
                </button>
                <button type="button" className="booking-modal-secondary" onClick={closeReview}>
                  Continue exploring
                </button>
              </div>
            ) : (
              <>
                <p className="booking-modal-eyebrow">REVIEW YOUR RESERVATION</p>
                <h2 id="booking-modal-title">Confirm your tickets</h2>
                <p className="booking-modal-copy">
                  Check the details below before confirming your booking.
                </p>
                <div className="booking-review-event">
                  <span>{review.event.category}</span>
                  <strong>{review.event.name}</strong>
                  <small>{formatEventDate(review.event.starts_at)} · {review.event.venue}</small>
                </div>
                <div className="booking-review-line">
                  <span>{review.tickets} {review.tickets === 1 ? "ticket" : "tickets"} × {formatRupees(review.event.ticket_price)}</span>
                  <strong>{formatRupees(Number(review.event.ticket_price) * review.tickets)}</strong>
                </div>
                <p className="booking-review-note">
                  Your reservation will be confirmed only after the server accepts it and updates the available seats.
                </p>
                {bookingError && (
                  <div className="bookings-alert" role="alert">
                    <p>{bookingError}</p>
                    <button type="button" onClick={() => setBookingError(null)}>Dismiss</button>
                  </div>
                )}
                <div className="booking-modal-actions">
                  <button
                    type="button"
                    className="booking-modal-secondary"
                    onClick={closeReview}
                    disabled={isBooking}
                  >
                    Go back
                  </button>
                  <button
                    type="button"
                    className="booking-modal-primary"
                    onClick={() => void confirmBooking()}
                    disabled={isBooking}
                  >
                    {isBooking ? "Confirming..." : "Confirm booking"}
                  </button>
                </div>
              </>
            )}
          </section>
        </div>
      )}

      {lastBookingId !== null && !review && (
        <p className="live-events-feedback" role="status">
          Booking #{lastBookingId} was confirmed.
        </p>
      )}
    </section>
  );
}

export default LiveEventsSection;
