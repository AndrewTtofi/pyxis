/** Money is integer cents in EUR everywhere; format only at the edge. */
export function formatMoney(cents: number, locale: string, opts: { sign?: boolean; precise?: boolean } = {}) {
  const value = cents / 100;
  const text = new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: opts.precise ? 2 : 0,
    minimumFractionDigits: opts.precise ? 2 : 0,
    signDisplay: opts.sign ? "exceptZero" : "auto",
  }).format(value);
  return text;
}

export function formatDate(iso: string, locale: string, style: "short" | "long" = "short") {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`);
  return new Intl.DateTimeFormat(locale, style === "long"
    ? { day: "numeric", month: "long", year: "numeric" }
    : { day: "numeric", month: "short" }).format(d);
}

export function formatDateTime(iso: string, locale: string) {
  return new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}
