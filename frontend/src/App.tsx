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

      <main className="relative mx-auto flex min-h-[calc(100vh-81px)] max-w-7xl items-center px-6 py-20 lg:px-10">
        <div className="hero-glow hero-glow-purple" aria-hidden="true" />
        <div className="hero-glow hero-glow-blue" aria-hidden="true" />

        <section className="relative z-10 max-w-4xl">
          <div className="hero-eyebrow">
            <span className="status-dot" />
            YOUR NEXT EXPERIENCE STARTS HERE
          </div>

          <h1 className="mt-8 max-w-4xl text-5xl font-semibold leading-[1.08] tracking-tight sm:text-6xl lg:text-7xl">
            Make room for
            <span className="gradient-heading block">unforgettable moments.</span>
          </h1>

          <p className="mt-7 max-w-2xl text-base leading-8 text-slate-300 sm:text-lg">
            A new way to discover events, find your people, and book the
            experiences worth looking forward to.
          </p>

          <div className="mt-12 flex flex-wrap items-center gap-3">
            <span className="glass-chip">Discover something new</span>
            <span className="glass-chip">Make every moment count</span>
          </div>

          <div className="mt-16 flex items-center gap-4 text-sm text-slate-400">
            <span className="h-px w-12 bg-gradient-to-r from-violet-400 to-transparent" />
            <span className="tracking-wide">A little more life, well planned.</span>
          </div>
        </section>
      </main>
    </div>
  );
}

export default App;
