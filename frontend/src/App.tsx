function App() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center px-6 py-5">
          <span className="text-sm font-semibold tracking-wide">
            EVENT BOOKING
          </span>
        </div>
      </header>

      <main className="mx-auto flex max-w-6xl flex-col px-6 py-20">
        <p className="text-sm font-semibold tracking-wider text-indigo-600">
          FRONTEND FOUNDATION
        </p>
        <h1 className="mt-3 text-4xl font-semibold tracking-tight">
          Event Ticket Booking
        </h1>
        <p className="mt-4 max-w-2xl text-base leading-7 text-slate-600">
          React, TypeScript, Vite, and Tailwind CSS are configured. The
          application experience will be built one feature at a time.
        </p>
      </main>
    </div>
  );
}

export default App;
