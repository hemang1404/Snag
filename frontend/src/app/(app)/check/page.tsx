import { Suspense } from "react";
import CheckView, { CheckSkeleton } from "@/components/check/check-view";

// The check id is in the query string, which a static page only knows in the browser, so the
// client view (which reads it with useSearchParams) sits in a Suspense boundary.
export default function Page() {
  return (
    <Suspense fallback={<CheckSkeleton />}>
      <CheckView />
    </Suspense>
  );
}
