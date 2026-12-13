"use client";
import { RequireConnection } from "../../src/RequireConnection";

/** Frame of the setup pages (needs a connection). */
export default function SetupLayout({ children }) {
  return <RequireConnection>{children}</RequireConnection>;
}
