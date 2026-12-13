"use client";
// "/settings/advanced" : a few plain options (cameras, screen, voice, driving help, incidents)
import { AdvancedPage } from "../../../src/screens/AdvancedPage";
import { useDA, useGo } from "../../../src/DAProvider";

/** Route /settings/advanced: the Advanced screen. */
export default function Page() {
  const { da } = useDA();
  const go = useGo();
  return <AdvancedPage da={da} go={go} />;
}
