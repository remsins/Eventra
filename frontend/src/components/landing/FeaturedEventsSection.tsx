import { useState } from "react";

type EventArtworkKind = "music" | "technology" | "arts";
type EventCategoryFilter = "all" | EventArtworkKind;

type EventPreview = {
  id: string;
  category: string;
  title: string;
  date: string;
  venue: string;
  startingPrice: string;
  artwork: EventArtworkKind;
  accentLabel: string;
};

const previewEvents: EventPreview[] = [
  {
    id: "afterglow-sessions",
    category: "LIVE MUSIC",
    title: "Afterglow Sessions",
    date: "FRI, 12 FEB 2027 · 7:30 PM",
    venue: "The Open Air Theatre",
    startingPrice: "₹1,499",
    artwork: "music",
    accentLabel: "AN EVENING IN SOUND",
  },
  {
    id: "future-forward",
    category: "TECHNOLOGY",
    title: "Future Forward",
    date: "SAT, 20 FEB 2027 · 10:00 AM",
    venue: "The Innovation Hall",
    startingPrice: "₹899",
    artwork: "technology",
    accentLabel: "IDEAS WITHOUT LIMITS",
  },
  {
    id: "the-art-of-night",
    category: "ARTS & CULTURE",
    title: "The Art of Night",
    date: "SAT, 27 FEB 2027 · 6:00 PM",
    venue: "The Gallery District",
    startingPrice: "₹599",
    artwork: "arts",
    accentLabel: "SEE THINGS DIFFERENTLY",
  },
];

const categoryFilters: {
  label: string;
  value: EventCategoryFilter;
}[] = [
  { label: "All experiences", value: "all" },
  { label: "Live music", value: "music" },
  { label: "Technology", value: "technology" },
  { label: "Arts & culture", value: "arts" },
];

function EventArtwork({ event }: { event: EventPreview }) {
  return (
    <div
      className={`event-art event-art-${event.artwork}`}
      role="img"
      aria-label={`${event.category} abstract artwork`}
    >
      <div className="event-art-topline">
        <span>EVENT BOOKING</span>
        <span>PREVIEW / 0{previewEvents.indexOf(event) + 1}</span>
      </div>

      {event.artwork === "music" && (
        <div className="music-visual">
          <div className="music-disc">
            <div className="music-disc-center" />
          </div>
          <div className="music-wave music-wave-one" />
          <div className="music-wave music-wave-two" />
          <span className="art-spark art-spark-one">✦</span>
          <span className="art-spark art-spark-two">✧</span>
        </div>
      )}

      {event.artwork === "technology" && (
        <div className="tech-visual">
          <div className="tech-orbit tech-orbit-one" />
          <div className="tech-orbit tech-orbit-two" />
          <div className="tech-core">↗</div>
          <span className="tech-node tech-node-one" />
          <span className="tech-node tech-node-two" />
          <span className="tech-node tech-node-three" />
          <span className="tech-node tech-node-four" />
        </div>
      )}

      {event.artwork === "arts" && (
        <div className="arts-visual">
          <div className="arts-frame arts-frame-one" />
          <div className="arts-frame arts-frame-two" />
          <div className="arts-sun" />
          <div className="arts-horizon" />
          <div className="arts-horizon arts-horizon-two" />
        </div>
      )}

      <span className="event-art-caption">{event.accentLabel}</span>
    </div>
  );
}

function EventCard({ event }: { event: EventPreview }) {
  return (
    <article className="event-card">
      <EventArtwork event={event} />

      <div className="event-card-body">
        <div className="event-card-category">{event.category}</div>
        <h3 className="event-card-title">{event.title}</h3>

        <div className="event-card-details">
          <div className="event-detail">
            <span className="event-detail-icon" aria-hidden="true">
              ◷
            </span>
            <span>{event.date}</span>
          </div>
          <div className="event-detail">
            <span className="event-detail-icon" aria-hidden="true">
              ⌖
            </span>
            <span>{event.venue}</span>
          </div>
        </div>

        <div className="event-card-footer">
          <div>
            <span className="event-price-label">STARTING FROM</span>
            <strong className="event-price">{event.startingPrice}</strong>
          </div>
          <span className="preview-label">SAMPLE</span>
        </div>
      </div>
    </article>
  );
}

function FeaturedEventsSection() {
  const [activeCategory, setActiveCategory] =
    useState<EventCategoryFilter>("all");
  const [searchQuery, setSearchQuery] = useState("");

  const normalizedQuery = searchQuery.trim().toLocaleLowerCase();

  const filteredEvents = previewEvents.filter((event) => {
    const matchesCategory =
      activeCategory === "all" || event.artwork === activeCategory;
    const searchableText = `${event.title} ${event.venue} ${event.category}`
      .toLocaleLowerCase();
    const matchesSearch =
      normalizedQuery.length === 0 || searchableText.includes(normalizedQuery);

    return matchesCategory && matchesSearch;
  });

  return (
    <section id="discover" className="featured-events" aria-labelledby="featured-events-title">
      <div className="featured-events-heading">
        <div>
          <p className="section-eyebrow">A LITTLE SOMETHING TO LOOK FORWARD TO</p>
          <h2 id="featured-events-title" className="featured-events-title">
            Moments worth <span className="gradient-heading">showing up for.</span>
          </h2>
          <p className="featured-events-description">
            A glimpse of the experiences you’ll be able to discover here.
          </p>
        </div>
        <span className="preview-notice">SAMPLE LISTINGS</span>
      </div>

      <div className="event-search">
        <label className="event-search-field">
          <span className="event-search-icon" aria-hidden="true">
            ⌕
          </span>
          <span className="sr-only">Search events, venues, or categories</span>
          <input
            type="search"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            placeholder="Search events, venues, or categories..."
            autoComplete="off"
          />
          {searchQuery.length > 0 && (
            <button
              className="event-search-clear"
              type="button"
              onClick={() => setSearchQuery("")}
              aria-label="Clear event search"
            >
              Clear
            </button>
          )}
        </label>
      </div>

      <div className="event-category-toolbar">
        <div
          className="event-category-filters"
          role="group"
          aria-label="Filter preview events by category"
        >
          {categoryFilters.map((filter) => {
            const isActive = activeCategory === filter.value;

            return (
              <button
                key={filter.value}
                type="button"
                className={`event-category-filter${isActive ? " is-active" : ""}`}
                aria-pressed={isActive}
                onClick={() => setActiveCategory(filter.value)}
              >
                {filter.label}
              </button>
            );
          })}
        </div>

        <p className="event-results-count" aria-live="polite">
          Showing {filteredEvents.length} of {previewEvents.length} sample events
        </p>
      </div>

      {filteredEvents.length > 0 ? (
        <div className="featured-events-grid">
          {filteredEvents.map((event) => (
            <EventCard key={event.id} event={event} />
          ))}
        </div>
      ) : (
        <div className="event-empty-state" role="status">
          <span className="event-empty-icon" aria-hidden="true">
            ⌕
          </span>
          <h3>No matching events</h3>
          <p>
            Try another event name, venue, or category, or clear your filters.
          </p>
          <button
            type="button"
            className="event-empty-reset"
            onClick={() => {
              setSearchQuery("");
              setActiveCategory("all");
            }}
          >
            Clear search and filters
          </button>
        </div>
      )}

      <p className="featured-events-footnote">
        These are illustrative preview listings. Live events will come from the
        booking API in a later step.
      </p>
    </section>
  );
}

export default FeaturedEventsSection;
