import { useState } from "react";
import AuthPanel, { type AuthMode } from "./components/auth/AuthPanel";
import FeaturedEventsSection from "./components/landing/FeaturedEventsSection";
import HeroSection from "./components/landing/HeroSection";
import SiteNavigation from "./components/navigation/SiteNavigation";

const ACCESS_TOKEN_KEY = "event-booking-access-token";

function App() {
  const [authMode, setAuthMode] = useState<AuthMode | null>(null);
  const [isAuthenticated, setIsAuthenticated] = useState(
    () => Boolean(window.sessionStorage.getItem(ACCESS_TOKEN_KEY)),
  );

  function handleAuthenticated(token: string) {
    window.sessionStorage.setItem(ACCESS_TOKEN_KEY, token);
    setIsAuthenticated(true);
    setAuthMode(null);
  }

  function handleLogout() {
    window.sessionStorage.removeItem(ACCESS_TOKEN_KEY);
    setIsAuthenticated(false);
    setAuthMode(null);
  }

  return (
    <div className="app-shell min-h-screen overflow-hidden text-white">
      <SiteNavigation
        isAuthenticated={isAuthenticated}
        onOpenAuth={setAuthMode}
        onOpenDiscover={() => setAuthMode(null)}
        onLogout={handleLogout}
      />

      {authMode ? (
        <main className="auth-page">
          <AuthPanel
            initialMode={authMode}
            onAuthenticated={handleAuthenticated}
            onBackToDiscover={() => setAuthMode(null)}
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

          <FeaturedEventsSection />
        </main>
      )}
    </div>
  );
}

export default App;
