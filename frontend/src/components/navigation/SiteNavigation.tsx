import type { AuthMode } from "../auth/AuthPanel";

export type SitePage = "discover" | "bookings" | "account" | "admin";

type SiteNavigationProps = {
  isAuthenticated: boolean;
  currentUserRole: string | null;
  activePage: SitePage;
  onOpenAuth: (mode: AuthMode) => void;
  onOpenDiscover: () => void;
  onOpenBookings: () => void;
  onOpenAccount: () => void;
  onOpenAdmin: () => void;
  onLogout: () => void;
};

function SiteNavigation({
  isAuthenticated,
  currentUserRole,
  activePage,
  onOpenAuth,
  onOpenDiscover,
  onOpenBookings,
  onOpenAccount,
  onOpenAdmin,
  onLogout,
}: SiteNavigationProps) {
  return (
    <header className="site-header">
      <div className="site-header-inner mx-auto max-w-7xl px-6 lg:px-10">
        <a className="brand-lockup" href="/" aria-label="Event Booking home" onClick={(event) => {
          event.preventDefault();
          onOpenDiscover();
        }}>
          <span className="brand-mark" aria-hidden="true">✦</span>
          <span className="brand-name">EVENT BOOKING</span>
        </a>

        <nav className="site-nav-links" aria-label="Primary navigation">
          <button className={`site-nav-link${activePage === "discover" ? " is-active" : ""}`} type="button" aria-current={activePage === "discover" ? "page" : undefined} onClick={onOpenDiscover}>
            Discover
          </button>
          <button className={`site-nav-link${activePage === "bookings" ? " is-active" : ""}`} type="button" aria-current={activePage === "bookings" ? "page" : undefined} onClick={onOpenBookings}>
            My Bookings
          </button>
          {isAuthenticated && (
            <button className={`site-nav-link${activePage === "account" ? " is-active" : ""}`} type="button" aria-current={activePage === "account" ? "page" : undefined} onClick={onOpenAccount}>
              Account
            </button>
          )}
          {isAuthenticated && currentUserRole === "admin" && (
            <button className={`site-nav-link site-nav-admin${activePage === "admin" ? " is-active" : ""}`} type="button" aria-current={activePage === "admin" ? "page" : undefined} onClick={onOpenAdmin}>
              Admin
            </button>
          )}
        </nav>

        <div className="site-nav-actions" aria-label="Account actions">
          {isAuthenticated ? (
            <>
              {currentUserRole === "admin" && <span className="site-nav-session">ADMIN</span>}
              <button className="site-nav-login" type="button" onClick={onLogout}>Sign out</button>
            </>
          ) : (
            <>
              <button className="site-nav-login" type="button" onClick={() => onOpenAuth("login")}>Log in</button>
              <button className="site-nav-register" type="button" onClick={() => onOpenAuth("register")}>
                Register <span aria-hidden="true">↗</span>
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}

export default SiteNavigation;
