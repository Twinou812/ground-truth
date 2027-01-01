"use client";
import { useEffect, useState } from "react";
import { keepPick, pickOf } from "@/lib/steps";

/** useState that is still there when a person comes back to the first page from a report or another page. */
export function useKept<T>(key: string, none: T) {
  const [x, set] = useState<T>(() => pickOf(key, none));
  useEffect(() => keepPick(key, x), [key, x]);
  return [x, set] as const;
}
