"use client";

/** Shown if something on a page breaks, in place of a blank screen. */
export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="space-y-4 text-lg">
      <h1 className="text-3xl font-bold">Something went wrong / Algo salió mal</h1>
      <p>This page hit a problem. Nothing you typed was sent anywhere.</p>
      <p lang="es">Esta página tuvo un problema. Nada de lo que escribió se mandó a ningún lado.</p>
      <button
        type="button"
        onClick={reset}
        className="min-h-12 rounded-xl border-2 border-stone-600 bg-white px-5 py-2 text-lg font-semibold"
      >
        Try again / Intentar de nuevo
      </button>
    </div>
  );
}
