import Link from "next/link";

/** Shown for an address that doesn't exist, in both languages, with a way home. */
export default function NotFound() {
  return (
    <div className="space-y-4 text-lg">
      <h1 className="text-3xl font-bold">Page not found / No se encontró la página</h1>
      <p>There&apos;s no page at this address. It may have moved, or a letter may be off.</p>
      <p lang="es">No hay ninguna página en esta dirección. Puede que se haya movido, o que falte o sobre una letra.</p>
      <p>
        <Link href="/" className="font-semibold underline">
          Go to the Ground Truth home page / Ir a la página principal
        </Link>
      </p>
    </div>
  );
}
