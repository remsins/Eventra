function HeroSection() {
  return (
    <section
      className="hero-section relative z-10"
      aria-labelledby="hero-title"
    >
      <div className="hero-copy">
        <div className="hero-eyebrow">
          <span className="status-dot" aria-hidden="true" />
          MAKE PLANS WORTH REMEMBERING
        </div>

        <h1
          id="hero-title"
          className="hero-title mt-8 text-5xl font-semibold leading-[1.08] tracking-tight sm:text-6xl lg:text-7xl"
        >
          Find your next
          <span className="gradient-heading block">great moment.</span>
        </h1>

        <p className="hero-description mt-7 max-w-xl text-base leading-8 sm:text-lg">
          From live music to unforgettable gatherings, discover experiences
          worth making time for.
        </p>

        <div className="hero-note mt-12 flex items-center gap-4 text-sm">
          <span className="hero-note-line" aria-hidden="true" />
          <span>Discover more. Experience more.</span>
        </div>
      </div>

      <div className="hero-art" aria-hidden="true">
        <div className="hero-art-orbit hero-art-orbit-outer" />
        <div className="hero-art-orbit hero-art-orbit-inner" />
        <div className="hero-art-glow" />

        <div className="experience-pass">
          <div className="pass-topline">
            <span className="pass-brand-mark">✦</span>
            <span>EVENT BOOKING</span>
            <span className="pass-edition">NO. 001</span>
          </div>

          <div className="pass-main">
            <span className="pass-kicker">YOUR INVITATION TO</span>
            <p className="pass-title">
              MAKE
              <span>MEMORIES</span>
              <span className="pass-title-accent">HAPPEN.</span>
            </p>
          </div>

          <div className="pass-divider">
            <span />
            <span />
          </div>

          <div className="pass-footer">
            <div>
              <span className="pass-label">THE NEXT CHAPTER</span>
              <strong>IS YOURS TO DISCOVER</strong>
            </div>
            <div className="pass-code">
              <span />
              <span />
              <span />
              <span />
              <span />
              <span />
              <span />
              <span />
              <span />
              <span />
              <span />
              <span />
            </div>
          </div>
        </div>

        <div className="floating-orb floating-orb-purple" />
        <div className="floating-orb floating-orb-blue" />
      </div>
    </section>
  );
}

export default HeroSection;
