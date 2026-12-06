"use client";

import dynamic from "next/dynamic";

const GlobalPlayerHost = dynamic(() => import("./GlobalPlayerHost"), {
  ssr: false,
});

export default function DeferredGlobalPlayer() {
  return <GlobalPlayerHost />;
}
