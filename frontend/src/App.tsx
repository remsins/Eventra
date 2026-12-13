import { useCallback, useState } from "react";
import AuthPanel, { type AuthMode } from "./components/auth/AuthPanel";
import FeaturedEventsSection from "./components/landing/FeaturedEventsSection";
import HeroSection from "./components/landing/HeroSection";
import MyBookingsPanel from "./components/bookings/MyBookingsPanel";
import LiveEventsSection from "./components/events/LiveEventsSection";
import SiteNavigation, { type SitePage } from "./components/navigation/SiteNavigation";

const ACCESS_TOKEN_KEY = "event-booking-access-token";

function App() {
  const [authMode, setAuthMode] = useState<AuthMode | null>(null);
  const [activePage, setActivePage] = useState<SitePage>("discover");
  const [returnToBookingsAfterLogin, setReturnToBookingsAfterLogin] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(
    () => Boolean(window.sessionStorage.getItem(ACCESS_TOKEN_KEY)),
  );

  function handleAuthenticated(token: string) {
    window.sessionStorage.setItem(ACCESS_TOKEN_KEY, token);
    setIsAuthenticated(true);
    setAuthMode(null);
    if (returnToBookingsAfterLogin) {
      setActivePage("bookings");
      setReturnToBookingsAfterLogin(false);
    }
  }

  function handleOpenDiscover() {
    setActivePage("discover");
    setAuthMode(null);
    setReturnToBookingsAfterLogin(false);
  }

  function handleOpenBookings() {
    setAuthMode(null);
    if (isAuthenticated) {
      setActivePage("bookings");
      return;
    }

    setReturnToBookingsAfterLogin(true);
    setAuthMode("login");
  }

  function handleLogout() {
    window.sessionStorage.removeItem(ACCESS_TOKEN_KEY);
    setIsAuthenticated(false);
    setActivePage("discover");
    setAuthMode(null);
    setReturnToBookingsAfterLogin(false);
  }

  const handleSessionExpired = useCallback(() => {
    window.sessionStorage.removeItem(ACCESS_TOKEN_KEY);
    setIsAuthenticated(false);
    setActivePage("discover");
    setAuthMode("login");
    setReturnToBookingsAfterLogin(false);
  }, []);

  const accessToken = window.sessionStorage.getItem(ACCESS_TOKEN_KEY) ?? "";

  return (
    <div className="app-shell min-h-screen overflow-hidden text-white">
      <SiteNavigation
        isAuthenticated={isAuthenticated}
        activePage={activePage}
        onOpenAuth={(mode) => {
          setReturnToBookingsAfterLogin(false);
          setAuthMode(mode);
        }}
        onOpenDiscover={handleOpenDiscover}
        onOpenBookings={handleOpenBookings}
        onLogout={handleLogout}
      />

      {authMode ? (
        <main className="auth-page">
          <AuthPanel
            initialMode={authMode}
            onAuthenticated={handleAuthenticated}
            onBackToDiscover={handleOpenDiscover}
          />
        </main>
      ) : activePage === "bookings" ? (
        <main className="bookings-page">
          <MyBookingsPanel
            accessToken={accessToken}
            onSessionExpired={handleSessionExpired}
            onDiscover={handleOpenDiscover}
          />
        </main>
      ) : (
        <main className="relative mx-auto max-w-7xl px-6 lg:px-10">
          {isAuthenticated && (
            <div className="signed-in-notice" role="status">
              You’re signed in. Your account session is active in this browser tab.
            </div>
          )}
          <section className="hero-stage relative flex min-h-[calc(100svh-81px)] items-center py-16 lg:py-20">
            <div className="hero-glow hero-glow-purple" aria-hidden="true" />
            <div className="hero-glow hero-glow-blue" aria-hidden="true" />
            <HeroSection />
          </section>

          <LiveEventsSection
            isAuthenticated={isAuthenticated}
            accessToken={accessToken}
            onRequestLogin={() => {
              setReturnToBookingsAfterLogin(false);
              setAuthMode("login");
            }}
            onSessionExpired={handleSessionExpired}
            onViewBookings={handleOpenBookings}
          />

          <FeaturedEventsSection />
        </main>
      )}
    </div>
  );
}

export default App;
