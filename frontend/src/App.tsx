import FeaturedEventsSection from "./components/landing/FeaturedEventsSection";
import HeroSection from "./components/landing/HeroSection";
import SiteNavigation from "./components/navigation/SiteNavigation";

function App() {
  return (
    <div className="app-shell min-h-screen overflow-hidden text-white">
      <SiteNavigation />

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
