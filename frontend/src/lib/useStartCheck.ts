"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, ApiError } from "./api";
import type { CheckRequest } from "./types";

/** Starts a check and opens its page. `starting` names the request in flight (any key you like). */
export function useStartCheck() {
  const router = useRouter();
  const [starting, setStarting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const start = async (key: string, req: CheckRequest) => {
    setStarting(key);
    setError(null);
    try {
      const { check_id } = await api.start(req);
      router.push(`/check?id=${check_id}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
      setStarting(null);
    }
  };

  return { start, starting, error };
}
