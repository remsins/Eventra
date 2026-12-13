import type { AuthMode } from "../auth/AuthPanel";

type SiteNavigationProps = {
  isAuthenticated: boolean;
  onOpenAuth: (mode: AuthMode) => void;
  onOpenDiscover: () => void;
  onLogout: () => void;
};

function SiteNavigation({
  isAuthenticated,
  onOpenAuth,
  onOpenDiscover,
  onLogout,
}: SiteNavigationProps) {
  return (
    <header className="site-header">
      <div className="site-header-inner mx-auto max-w-7xl px-6 lg:px-10">
        <a
          className="brand-lockup"
          href="/"
          aria-label="Event Booking home"
          onClick={(event) => {
            event.preventDefault();
            onOpenDiscover();
          }}
        >
          <span className="brand-mark" aria-hidden="true">
            ✦
          </span>
          <span className="brand-name">EVENT BOOKING</span>
        </a>

        <nav className="site-nav-links" aria-label="Primary navigation">
          <a
            className="site-nav-link is-active"
            href="#discover"
            aria-current="page"
            onClick={onOpenDiscover}
          >
            Discover
          </a>
          <button
            className="site-nav-link site-nav-unavailable"
            type="button"
            disabled
            title="My Bookings will be available in a later step."
            aria-label="My Bookings, coming soon"
          >
            My Bookings
            <span className="site-nav-soon">SOON</span>
          </button>
        </nav>

        <div className="site-nav-actions" aria-label="Account actions">
          {isAuthenticated ? (
            <>
              <span className="site-nav-session">SIGNED IN</span>
              <button className="site-nav-login" type="button" onClick={onLogout}>
                Sign out
              </button>
            </>
          ) : (
            <>
              <button
                className="site-nav-login"
                type="button"
                onClick={() => onOpenAuth("login")}
              >
                Log in
              </button>
              <button
                className="site-nav-register"
                type="button"
                onClick={() => onOpenAuth("register")}
              >
                Register
                <span aria-hidden="true">↗</span>
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}

export default SiteNavigation;
