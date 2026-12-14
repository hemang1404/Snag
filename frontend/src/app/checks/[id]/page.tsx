import { Suspense } from "react";
import CheckView, { CheckSkeleton } from "@/components/check/check-view";

// The check id is only known at request time, so the client view (which reads it with
// useParams) sits in a Suspense boundary and the static shell shows a skeleton.
export default function Page() {
  return (
    <Suspense fallback={<CheckSkeleton />}>
      <CheckView />
    </Suspense>
  );
}
