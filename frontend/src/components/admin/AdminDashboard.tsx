import { useEffect, useState, type FormEvent } from "react";
import {
  addAdminEventSeats,
  AdminApiError,
  createAdminEvent,
  deleteAdminEvent,
  getAdminBookings,
  getAdminEvents,
  getAdminSalesSummary,
  updateAdminEvent,
  type AdminBookingPage,
  type AdminSalesSummary,
  type EventMutation,
} from "../../lib/adminApi";
import type { UpcomingEvent } from "../../lib/bookingsApi";

type Props = { accessToken: string; onSessionExpired: () => void };
type Draft = {
  event_code: string;
  name: string;
  venue: string;
  category: string;
  starts_at: string;
  ticket_price: string;
  seats_available: string;
};

const emptyDraft: Draft = {
  event_code: "",
  name: "",
  venue: "",
  category: "",
  starts_at: "",
  ticket_price: "",
  seats_available: "0",
};

function toLocalDateTime(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}

function displayDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function displayPrice(value: string) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return value;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(amount);
}

function AdminDashboard({ accessToken, onSessionExpired }: Props) {
  const [events, setEvents] = useState<UpcomingEvent[]>([]);
  const [salesSummary, setSalesSummary] = useState<AdminSalesSummary | null>(null);
  const [bookingPage, setBookingPage] = useState<AdminBookingPage | null>(null);
  const [bookingStatus, setBookingStatus] = useState<"all" | "confirmed" | "cancelled">("all");
  const [bookingEventId, setBookingEventId] = useState("all");
  const [bookingPageNumber, setBookingPageNumber] = useState(1);
  const [bookingLoading, setBookingLoading] = useState(true);
  const [bookingError, setBookingError] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [addingSeatsId, setAddingSeatsId] = useState<number | null>(null);
  const [seatCount, setSeatCount] = useState("10");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [pageError, setPageError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setPageError(null);
      try {
        const [rows, summary] = await Promise.all([
          getAdminEvents(accessToken),
          getAdminSalesSummary(accessToken),
        ]);
        if (active) {
          setEvents(rows);
          setSalesSummary(summary);
        }
      } catch (error) {
        if (!active) return;
        if (error instanceof AdminApiError && error.status === 401) {
          onSessionExpired();
        } else {
          setPageError(error instanceof Error ? error.message : "Could not load events.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => { active = false; };
  }, [accessToken, onSessionExpired, refreshKey]);

  useEffect(() => {
    let active = true;

    async function loadBookings() {
      setBookingLoading(true);
      setBookingError(null);
      try {
        const result = await getAdminBookings(accessToken, {
          skip: (bookingPageNumber - 1) * 10,
          limit: 10,
          bookingStatus,
          eventId: bookingEventId,
        });
        if (active) setBookingPage(result);
      } catch (error) {
        if (!active) return;
        if (error instanceof AdminApiError && error.status === 401) {
          onSessionExpired();
        } else {
          setBookingError(
            error instanceof Error ? error.message : "Could not load booking records.",
          );
        }
      } finally {
        if (active) setBookingLoading(false);
      }
    }

    void loadBookings();
    return () => { active = false; };
  }, [
    accessToken,
    onSessionExpired,
    bookingStatus,
    bookingEventId,
    bookingPageNumber,
    refreshKey,
  ]);

  function resetForm() {
    setDraft(emptyDraft);
    setEditingId(null);
    setFormError(null);
  }

  function editEvent(event: UpcomingEvent) {
    setDraft({
      event_code: event.event_code,
      name: event.name,
      venue: event.venue,
      category: event.category,
      starts_at: toLocalDateTime(event.starts_at),
      ticket_price: event.ticket_price,
      seats_available: String(event.seats_available),
    });
    setEditingId(event.id);
    setFormError(null);
    setFeedback(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function saveEvent(submitEvent: FormEvent<HTMLFormElement>) {
    submitEvent.preventDefault();
    setFormError(null);
    setFeedback(null);

    const startsAt = new Date(draft.starts_at);
    const seats = Number(draft.seats_available);
    const price = Number(draft.ticket_price);
    if (!Number.isFinite(startsAt.getTime()) || startsAt.getTime() <= Date.now()) {
      setFormError("Choose an event date and time in the future.");
      return;
    }
    if (!Number.isInteger(seats) || seats < 0) {
      setFormError("Available seats must be a whole number of zero or more.");
      return;
    }
    if (!Number.isFinite(price) || price < 0 || !/^\d+(\.\d{1,2})?$/.test(draft.ticket_price)) {
      setFormError("Enter a valid ticket price with up to two decimal places.");
      return;
    }

    const payload: EventMutation = {
      event_code: draft.event_code.trim(),
      name: draft.name.trim(),
      venue: draft.venue.trim(),
      category: draft.category.trim(),
      starts_at: startsAt.toISOString(),
      ticket_price: draft.ticket_price,
      seats_available: seats,
    };

    setSaving(true);
    try {
      if (editingId === null) {
        const created = await createAdminEvent(accessToken, payload);
        setEvents((old) => [...old, created].sort(
          (a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime(),
        ));
        setFeedback("Event '" + created.name + "' created.");
      } else {
        const updated = await updateAdminEvent(accessToken, editingId, payload);
        setEvents((old) => old.map((item) => item.id === updated.id ? updated : item));
        setFeedback("Event '" + updated.name + "' updated.");
      }
      resetForm();
    } catch (error) {
      if (error instanceof AdminApiError && error.status === 401) {
        onSessionExpired();
      } else {
        setFormError(error instanceof Error ? error.message : "Could not save the event.");
      }
    } finally {
      setSaving(false);
    }
  }

  async function removeEvent(event: UpcomingEvent) {
    if (!window.confirm("Delete '" + event.name + "'? Events with booking history cannot be deleted.")) return;
    setBusyId(event.id);
    setPageError(null);
    setFeedback(null);
    try {
      await deleteAdminEvent(accessToken, event.id);
      setEvents((old) => old.filter((item) => item.id !== event.id));
      setFeedback("Event '" + event.name + "' deleted.");
      if (editingId === event.id) resetForm();
    } catch (error) {
      if (error instanceof AdminApiError && error.status === 401) {
        onSessionExpired();
      } else {
        setPageError(error instanceof Error ? error.message : "Could not delete event.");
      }
    } finally {
      setBusyId(null);
    }
  }

  async function addSeats(eventId: number) {
    const amount = Number(seatCount);
    if (!Number.isInteger(amount) || amount < 1) {
      setPageError("Enter a positive whole number of seats to add.");
      return;
    }
    setBusyId(eventId);
    setPageError(null);
    setFeedback(null);
    try {
      const updated = await addAdminEventSeats(accessToken, eventId, amount);
      setEvents((old) => old.map((item) => item.id === updated.id ? updated : item));
      setAddingSeatsId(null);
      setSeatCount("10");
      setFeedback(amount + " seats added to '" + updated.name + "'.");
    } catch (error) {
      if (error instanceof AdminApiError && error.status === 401) {
        onSessionExpired();
      } else {
        setPageError(error instanceof Error ? error.message : "Could not add seats.");
      }
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section className="admin-dashboard" aria-labelledby="admin-dashboard-title">
      <div className="admin-dashboard-heading">
        <div>
          <p className="section-eyebrow">EVENT OPERATIONS</p>
          <h1 id="admin-dashboard-title" className="admin-dashboard-title">
            Admin <span className="gradient-heading">dashboard.</span>
          </h1>
          <p className="admin-dashboard-description">
            Track event sales, publish new experiences and manage ticket availability.
          </p>
        </div>
        <div className="admin-role-badge">✦ ADMIN ACCESS</div>
      </div>

      {feedback && <p className="admin-feedback" role="status">{feedback}</p>}
      {pageError && (
        <div className="admin-alert" role="alert">
          <p>{pageError}</p>
          <button type="button" onClick={() => setPageError(null)}>Dismiss</button>
        </div>
      )}

      <section className="admin-sales-section" aria-labelledby="admin-sales-title">
        <div className="admin-sales-heading">
          <div>
            <p className="admin-panel-eyebrow">BOOKING PERFORMANCE</p>
            <h2 id="admin-sales-title">Sales overview</h2>
          </div>
          {salesSummary && (
            <span className="admin-sales-caption">
              Across {salesSummary.total_events} {salesSummary.total_events === 1 ? "event" : "events"}
            </span>
          )}
        </div>

        {loading ? (
          <div className="admin-sales-loading" role="status">Loading sales data...</div>
        ) : salesSummary ? (
          <>
            <div className="admin-sales-metrics">
              <article className="admin-sales-metric">
                <span>EVENTS TRACKED</span>
                <strong>{salesSummary.total_events}</strong>
                <small>Including past events</small>
              </article>
              <article className="admin-sales-metric">
                <span>CONFIRMED BOOKINGS</span>
                <strong>{salesSummary.confirmed_bookings}</strong>
                <small>{salesSummary.cancelled_bookings} cancelled</small>
              </article>
              <article className="admin-sales-metric">
                <span>TICKETS SOLD</span>
                <strong>{salesSummary.tickets_sold}</strong>
                <small>From confirmed bookings</small>
              </article>
              <article className="admin-sales-metric is-revenue">
                <span>CONFIRMED REVENUE</span>
                <strong>{displayPrice(salesSummary.revenue)}</strong>
                <small>Cancelled bookings excluded</small>
              </article>
            </div>

            <div className="admin-sales-table-wrap">
              <table className="admin-sales-table">
                <caption>Booking and revenue breakdown by event</caption>
                <thead>
                  <tr>
                    <th scope="col">Event</th>
                    <th scope="col">Event date</th>
                    <th scope="col">Bookings</th>
                    <th scope="col">Tickets sold</th>
                    <th scope="col">Seats left</th>
                    <th scope="col">Revenue</th>
                  </tr>
                </thead>
                <tbody>
                  {salesSummary.events.map((event) => (
                    <tr key={event.event_id}>
                      <td>
                        <strong>{event.name}</strong>
                        <small>{event.event_code}</small>
                      </td>
                      <td>{displayDate(event.starts_at)}</td>
                      <td>
                        <strong>{event.confirmed_bookings} confirmed</strong>
                        <small>{event.cancelled_bookings} cancelled</small>
                      </td>
                      <td>{event.tickets_sold}</td>
                      <td>{event.seats_available}</td>
                      <td className="admin-sales-revenue">{displayPrice(event.revenue)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {salesSummary.events.length === 0 && (
                <p className="admin-sales-empty">Sales metrics will appear here when events are created.</p>
              )}
            </div>
            <p className="admin-sales-note">
              Revenue reflects confirmed booking totals captured at booking time. Cancelled bookings are shown separately and excluded from sales totals.
            </p>
          </>
        ) : (
          <p className="admin-sales-empty">Sales metrics are currently unavailable.</p>
        )}
      </section>

      <section className="admin-bookings-section" aria-labelledby="admin-bookings-title">
        <div className="admin-bookings-heading">
          <div>
            <p className="admin-panel-eyebrow">RESERVATION ACTIVITY</p>
            <h2 id="admin-bookings-title">Booking register</h2>
            <p>Review attendee reservations and booking status.</p>
          </div>
          <span className="admin-bookings-count">
            {bookingPage ? bookingPage.total + " total records" : "Booking records"}
          </span>
        </div>

        <div className="admin-bookings-filters">
          <label>
            <span>Booking status</span>
            <select
              value={bookingStatus}
              onChange={(event) => {
                setBookingPageNumber(1);
                setBookingStatus(event.target.value as "all" | "confirmed" | "cancelled");
              }}
            >
              <option value="all">All statuses</option>
              <option value="confirmed">Confirmed</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </label>
          <label>
            <span>Event</span>
            <select
              value={bookingEventId}
              onChange={(event) => {
                setBookingPageNumber(1);
                setBookingEventId(event.target.value);
              }}
            >
              <option value="all">All events</option>
              {(salesSummary?.events ?? []).map((event) => (
                <option key={event.event_id} value={String(event.event_id)}>
                  {event.name} · {event.event_code}
                </option>
              ))}
            </select>
          </label>
        </div>

        {bookingError && <p className="admin-bookings-error" role="alert">{bookingError}</p>}

        {bookingLoading ? (
          <div className="admin-sales-loading" role="status">Loading booking register...</div>
        ) : bookingPage && bookingPage.items.length > 0 ? (
          <>
            <div className="admin-sales-table-wrap admin-bookings-table-wrap">
              <table className="admin-sales-table admin-bookings-table">
                <caption>Booking records, newest first</caption>
                <thead>
                  <tr>
                    <th scope="col">Booking</th>
                    <th scope="col">Attendee</th>
                    <th scope="col">Event</th>
                    <th scope="col">Tickets</th>
                    <th scope="col">Booking total</th>
                    <th scope="col">Booked on</th>
                    <th scope="col">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {bookingPage.items.map((booking) => (
                    <tr key={booking.id}>
                      <td><strong>#{booking.id}</strong></td>
                      <td className="admin-booking-email">{booking.attendee_email}</td>
                      <td>
                        <strong>{booking.event_name}</strong>
                        <small>{booking.event_code} · {displayDate(booking.event_starts_at)}</small>
                      </td>
                      <td>{booking.tickets}</td>
                      <td className="admin-sales-revenue">{displayPrice(booking.total_price)}</td>
                      <td>{displayDate(booking.booked_at)}</td>
                      <td>
                        <span className={"admin-booking-status " + booking.status}>
                          {booking.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="admin-bookings-pagination">
              <span>
                Showing {(bookingPageNumber - 1) * 10 + 1}–
                {Math.min(bookingPageNumber * 10, bookingPage.total)} of {bookingPage.total}
              </span>
              <div>
                <button
                  type="button"
                  className="admin-quiet-button"
                  onClick={() => setBookingPageNumber((page) => Math.max(1, page - 1))}
                  disabled={bookingPageNumber === 1 || bookingLoading}
                >
                  ← Previous
                </button>
                <strong>Page {bookingPageNumber} of {Math.max(1, Math.ceil(bookingPage.total / 10))}</strong>
                <button
                  type="button"
                  className="admin-quiet-button"
                  onClick={() => setBookingPageNumber((page) =>
                    Math.min(Math.max(1, Math.ceil(bookingPage.total / 10)), page + 1)
                  )}
                  disabled={
                    bookingPageNumber >= Math.max(1, Math.ceil(bookingPage.total / 10)) ||
                    bookingLoading
                  }
                >
                  Next →
                </button>
              </div>
            </div>
          </>
        ) : (
          <div className="admin-bookings-empty">
            <h3>No bookings match these filters</h3>
            <p>Try another event or status to view more reservations.</p>
          </div>
        )}
      </section>

      <section className="admin-form-panel" aria-labelledby="admin-form-title">
        <div className="admin-panel-heading">
          <div>
            <p className="admin-panel-eyebrow">
              {editingId === null ? "PUBLISH A NEW EXPERIENCE" : "EDIT EVENT #" + editingId}
            </p>
            <h2 id="admin-form-title">{editingId === null ? "Create event" : "Update event details"}</h2>
          </div>
          {editingId !== null && (
            <button type="button" className="admin-quiet-button" onClick={resetForm}>Cancel edit</button>
          )}
        </div>

        {formError && <p className="admin-alert-text" role="alert">{formError}</p>}
        <form className="admin-event-form" onSubmit={saveEvent}>
          <label><span>Event code</span><input value={draft.event_code} onChange={(e) => setDraft({ ...draft, event_code: e.target.value })} maxLength={50} placeholder="e.g. MUS-2027" required /></label>
          <label><span>Event name</span><input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} maxLength={200} placeholder="Event name" required /></label>
          <label><span>Venue</span><input value={draft.venue} onChange={(e) => setDraft({ ...draft, venue: e.target.value })} maxLength={255} placeholder="Venue or location" required /></label>
          <label><span>Category</span><input value={draft.category} onChange={(e) => setDraft({ ...draft, category: e.target.value })} maxLength={50} placeholder="e.g. concert" required /></label>
          <label><span>Start date and time</span><input type="datetime-local" value={draft.starts_at} onChange={(e) => setDraft({ ...draft, starts_at: e.target.value })} required /></label>
          <label><span>Ticket price (INR)</span><input type="number" min="0" step="0.01" value={draft.ticket_price} onChange={(e) => setDraft({ ...draft, ticket_price: e.target.value })} placeholder="499.00" required /></label>
          <label><span>Available seats</span><input type="number" min="0" step="1" value={draft.seats_available} onChange={(e) => setDraft({ ...draft, seats_available: e.target.value })} required /></label>
          <div className="admin-form-actions">
            <button className="admin-primary-button" type="submit" disabled={saving}>
              {saving ? "Saving..." : editingId === null ? "Publish event" : "Save changes"}
            </button>
          </div>
        </form>
      </section>

      <section className="admin-events-section" aria-labelledby="admin-events-title">
        <div className="admin-events-heading">
          <div><p className="admin-panel-eyebrow">CURRENT SCHEDULE</p><h2 id="admin-events-title">Upcoming events</h2></div>
          <button className="admin-quiet-button" type="button" onClick={() => setRefreshKey((v) => v + 1)} disabled={loading}>↻ Refresh dashboard</button>
        </div>

        {loading ? (
          <div className="bookings-loading" role="status"><span className="bookings-spinner" aria-hidden="true" />Loading event inventory...</div>
        ) : events.length === 0 ? (
          <div className="admin-empty-state"><span aria-hidden="true">✦</span><h3>No upcoming events yet</h3><p>Use the form above to publish the first event for customers.</p></div>
        ) : (
          <div className="admin-event-list">
            {events.map((event) => (
              <article className="admin-event-card" key={event.id}>
                <div className="admin-event-main">
                  <div>
                    <p className="admin-event-code">{event.event_code} · {event.category}</p>
                    <h3>{event.name}</h3>
                    <p className="admin-event-meta">{displayDate(event.starts_at)} · {event.venue}</p>
                  </div>
                  <span className={event.seats_available === 0 ? "admin-seat-count is-empty" : "admin-seat-count"}>{event.seats_available} seats</span>
                </div>
                <div className="admin-event-footer">
                  <strong>{displayPrice(event.ticket_price)}</strong>
                  <div className="admin-event-actions">
                    <button type="button" className="admin-quiet-button" onClick={() => editEvent(event)}>Edit</button>
                    <button type="button" className="admin-quiet-button" onClick={() => { setAddingSeatsId(addingSeatsId === event.id ? null : event.id); setSeatCount("10"); }}>Add seats</button>
                    <button type="button" className="admin-delete-button" disabled={busyId === event.id} onClick={() => void removeEvent(event)}>Delete</button>
                  </div>
                </div>
                {addingSeatsId === event.id && (
                  <div className="admin-add-seats-row">
                    <label><span>Additional seats</span><input type="number" min="1" step="1" value={seatCount} onChange={(e) => setSeatCount(e.target.value)} /></label>
                    <button type="button" className="admin-primary-button" disabled={busyId === event.id} onClick={() => void addSeats(event.id)}>{busyId === event.id ? "Adding..." : "Confirm"}</button>
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
        <p className="admin-footnote">This list shows upcoming events. Events with booking history are protected from deletion by the API.</p>
      </section>
    </section>
  );
}

export default AdminDashboard;
