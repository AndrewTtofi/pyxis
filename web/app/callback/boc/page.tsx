import { Suspense } from "react";

import { BocCallback } from "./boc-callback";

export default function Page() {
  return (
    <Suspense>
      <BocCallback />
    </Suspense>
  );
}
