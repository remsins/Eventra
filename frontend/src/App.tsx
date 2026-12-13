import FeaturedEventsSection from "./components/landing/FeaturedEventsSection";
import HeroSection from "./components/landing/HeroSection";

function App() {
  return (
    <div className="app-shell min-h-screen overflow-hidden text-white">
      <header className="site-header">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5 lg:px-10">
          <a className="brand-lockup" href="/" aria-label="Event Booking home">
            <span className="brand-mark" aria-hidden="true">
              ✦
            </span>
            <span className="brand-name">EVENT BOOKING</span>
          </a>

          <span className="hidden text-xs font-medium tracking-[0.22em] text-slate-400 sm:block">
            DISCOVER · BOOK · EXPERIENCE
          </span>
        </div>
      </header>

      <main className="relative mx-auto max-w-7xl px-6 lg:px-10">
        <section className="hero-stage relative flex min-h-[calc(100svh-81px)] items-center py-16 lg:py-20">
          <div className="hero-glow hero-glow-purple" aria-hidden="true" />
          <div className="hero-glow hero-glow-blue" aria-hidden="true" />
          <HeroSection />
        </section>

        <FeaturedEventsSection />
      </main>
    </div>
  );
}

export default App;
