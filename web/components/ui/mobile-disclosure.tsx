import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * Secondary detail that sits behind a native disclosure on phones (closed by default) and is always shown on
 * wider screens. `desktopTitle` is an optional heading shown above the content from `sm` up. The content is
 * rendered twice; the copy that does not apply is `display: none`, so assistive tech only meets one.
 */
export function MobileDisclosure({
  summary,
  desktopTitle,
  children,
  className,
}: {
  summary: string;
  desktopTitle?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("min-w-0", className)}>
      <details className="group sm:hidden">
        <summary className="flex min-h-11 cursor-pointer list-none items-center gap-1.5 rounded text-sm font-semibold text-ink focus-visible:outline-2 focus-visible:outline-verdigris [&::-webkit-details-marker]:hidden">
          <ChevronDown aria-hidden className="size-4 shrink-0 transition-transform group-open:rotate-180" />
          {summary}
        </summary>
        {children}
      </details>
      <div className="hidden sm:block">
        {desktopTitle}
        {children}
      </div>
    </div>
  );
}
