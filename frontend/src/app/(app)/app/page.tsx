import type { Metadata } from "next";
import Home from "@/components/home";

export const metadata: Metadata = { title: "Checks — Snag" };

export default function Page() {
  return <Home />;
}
