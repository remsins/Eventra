function SiteNavigation() {
  return (
    <header className="site-header">
      <div className="site-header-inner mx-auto max-w-7xl px-6 lg:px-10">
        <a className="brand-lockup" href="/" aria-label="Event Booking home">
          <span className="brand-mark" aria-hidden="true">
            ✦
          </span>
          <span className="brand-name">EVENT BOOKING</span>
        </a>

        <nav className="site-nav-links" aria-label="Primary navigation">
          <a className="site-nav-link is-active" href="#discover" aria-current="page">
            Discover
          </a>
          <button
            className="site-nav-link site-nav-unavailable"
            type="button"
            disabled
            title="My Bookings will be available when booking is implemented."
            aria-label="My Bookings, coming soon"
          >
            My Bookings
            <span className="site-nav-soon">SOON</span>
          </button>
        </nav>

        <div className="site-nav-actions" aria-label="Account actions">
          <button
            className="site-nav-login"
            type="button"
            disabled
            title="Login will be available when authentication is implemented."
          >
            Log in
          </button>
          <button
            className="site-nav-register"
            type="button"
            disabled
            title="Registration will be available when authentication is implemented."
          >
            Register
            <span aria-hidden="true">↗</span>
          </button>
        </div>
      </div>
    </header>
  );
}

export default SiteNavigation;
