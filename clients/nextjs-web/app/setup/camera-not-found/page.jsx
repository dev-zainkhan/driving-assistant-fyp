"use client";
// "/setup/camera-not-found?missing=left,back" : slide 15
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { CameraNotFoundPage } from "../../../src/screens/SetupPages";
import { useDA, useGo } from "../../../src/DAProvider";

/** Camera not found page with the missing cameras from the address. */
function NotFound() {
  const { da } = useDA();
  const go = useGo();
  const missing = (useSearchParams().get("missing") ?? "").split(",").filter(Boolean);
  return <CameraNotFoundPage da={da} go={go} missing={missing} />;
}

/** Route /setup/camera-not-found. */
export default function Page() {
  return (
    <Suspense>
      <NotFound />
    </Suspense>
  );
}
