// format (honest-format spec §5.1, §6): render a value to a display string under a named format. The
// formatter is selected from a table by name; an unknown name, or a numeric format applied to a value
// that is not a number, renders the value's own string form (§5.1, the total-fallback rule) — never
// NaN, null, or a thrown error. Pure: the same value and options give the same string, with no DOM and
// no clock. This spoke carries the numeric and text families; temporal, phone-family, compact, and
// smart formats land in the spokes that follow.
import { toDate, toNumber } from "./coerce.js";
import { convert } from "./convert.js";
import { detect } from "./detect.js";

const _DEFAULT_LOCALE = "en-US";
const _SMART_NUMBER = Symbol();
const _PRECISION_FORMATS = new Set([
  "number", "currency", "percent", "scientific", "abbreviated", "compact", "millions",
  "billions", "trillions", "filesize",
]);
const _CURRENCY_FORMATS = new Set(["currency", "accounting"]);
const _CURRENCY_CODE = /^[A-Za-z]{3}$/;

// The formats that need a parsed number. A value that does not parse renders as its own string.
const _NUMERIC = new Set([
  "number", "currency", "percent", "scientific", "accounting",
  "abbreviated", "compact", "millions", "billions", "trillions", "filesize", "duration", "fraction",
]);

// The formats that need a parsed date. A value that does not parse renders as its own string. `time` is
// not here: it self-guards, accepting a bare time-of-day string (`14:30`) that is not a full date.
const _TEMPORAL = new Set(["date", "datetime", "relative"]);

// Intl option sets for the named date styles (short/medium/long/full); iso and custom are handled
// outside this table. Data, not code.
const _DATE_OPTS = {
  short: { month: "numeric", day: "numeric", year: "numeric" },
  medium: { month: "short", day: "numeric", year: "numeric" },
  long: { month: "long", day: "numeric", year: "numeric" },
  full: { weekday: "long", month: "long", day: "numeric", year: "numeric" },
};

// Intl option sets for the named time styles, as functions of the resolved hour12 flag. There are no
// separate -24 entries: a `-24` style strips to its base and renders with hour12 forced false, which
// gives the identical string (Intl pads a numeric hour to two digits under 24-hour), so the -24 entries
// genX carried are redundant and not kept. Anonymous table values, not function points.
const _TIME_OPTS = {
  short: (hour12) => ({ hour: "numeric", minute: "numeric", hour12 }),
  medium: (hour12) => ({ hour: "numeric", minute: "numeric", second: "numeric", hour12 }),
  long: (hour12) => ({ hour: "numeric", minute: "numeric", second: "numeric", timeZoneName: "short", hour12 }),
};

// A bare time of day (`14:30` or `14:30:00`), parsed into 1970-01-01 so a time-only value formats.
const _CLOCK_TEXT = /^\d{1,2}:\d{2}(?::\d{2})?$/;
const _TIME_ONLY = /^(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$/;

// The relative-past ladder: [max diff-seconds exclusive, seconds per unit, unit label] with a null label
// for "just now". The relative-future ladder: [min abs-seconds inclusive, seconds per unit, unit label],
// falling to "in a moment". Data, not code.
const _PAST = [
  [60, 0, null],
  [3600, 60, "minute"],
  [86400, 3600, "hour"],
  [604800, 86400, "day"],
  [2419200, 604800, "week"],
  [31104000, 2592000, "month"],
];
const _SECONDS_PER_YEAR = 31536000;
const _FUTURE = [
  [86400, 86400, "day"],
  [3600, 3600, "hour"],
  [60, 60, "minute"],
];

// The fixed magnitude buckets for `abbreviated` above the variable K threshold. Data, not code.
const _ABBREV = [[1e12, "T"], [1e9, "B"], [1e6, "M"]];

// The filesize unit ladders, decimal and binary.
const _SIZE_DECIMAL = ["B", "KB", "MB", "GB", "TB", "PB"];
const _SIZE_BINARY = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"];

// Phone renderings of ten digits, keyed by phoneFormat. _US_PHONE is the subset that also reformats a
// +1 international number. Anonymous table values, not function points.
const _PHONE = {
  us: (d) => `(${d.slice(0, 3)}) ${d.slice(3, 6)}-${d.slice(6)}`,
  "us-dash": (d) => `${d.slice(0, 3)}-${d.slice(3, 6)}-${d.slice(6)}`,
  "us-dot": (d) => `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6)}`,
  intl: (d) => `+1 ${d.slice(0, 3)} ${d.slice(3, 6)} ${d.slice(6)}`,
};
const _US_PHONE = new Set(["us", "us-dash", "us-dot"]);

// duration render styles, over seconds already split into whole days/hours/minutes/seconds. `human` is
// `short`; `compact` and any unknown style are `clock`. Anonymous table values, not function points.
const _DURATION_ALIAS = { human: "short", compact: "clock" };
const _DURATION = {
  short: ({ d, h, m, s }) => {
    const parts = [[d, `${d}d`], [h, `${h}h`], [m, `${m}m`]]
      .filter(([count]) => count > 0).map(([, text]) => text);
    return [...parts, ...[`${s}s`].filter(() => s > 0 || parts.length === 0)].join(" ");
  },
  medium: ({ d, h, m, s }) => {
    const parts = [[d, `${d} day${d !== 1 ? "s" : ""}`], [h, `${h} hr`], [m, `${m} min`]]
      .filter(([count]) => count > 0).map(([, text]) => text);
    return [...parts, ...[`${s} sec`].filter(() => s > 0 || parts.length === 0)].join(" ");
  },
  long: ({ d, h, m, s }) => {
    const parts = [
      [d, `${d} day${d !== 1 ? "s" : ""}`],
      [h, `${h} hour${h !== 1 ? "s" : ""}`],
      [m, `${m} minute${m !== 1 ? "s" : ""}`],
    ].filter(([count]) => count > 0).map(([, text]) => text);
    return [...parts, ...[`${s} second${s !== 1 ? "s" : ""}`].filter(() => s > 0 || parts.length === 0)].join(", ");
  },
  clock: ({ d, h, m, s }) => {
    const hh = String(h).padStart(2, "0");
    const mm = String(m).padStart(2, "0");
    const ss = String(s).padStart(2, "0");
    return d > 0 ? `${d}:${hh}:${mm}:${ss}` : `${hh}:${mm}:${ss}`;
  },
};

// The coarsest power-of-two denominator whose fraction approximates the decimal within a hundredth — the
// default denominator for `fraction`. The 1/64 grid resolves any decimal to within 1/128 (< 0.01), so 64
// is the guaranteed fallback; genX's further 100 fallback is unreachable and is not carried.
const _DENOMINATORS = [2, 4, 8, 16, 32];
export function bestDenominator(decimal) {
  return _DENOMINATORS.find((den) => Math.abs(decimal - Math.round(decimal * den) / den) < 0.01) ?? 64;
}

// A date rendered through a pattern of tokens (YYYY, YY, MM, M, DD, D, HH, H, mm, m, ss, s) against the
// date's local-time components. Longer tokens are replaced before their prefixes (YYYY before YY, MM
// before M), so a two-digit field is not eaten by a one-digit token. Pure over the Date's own methods.
export function formatCustomDate(date, pattern) {
  const tokens = {
    YYYY: date.getFullYear(),
    YY: String(date.getFullYear()).slice(-2),
    MM: String(date.getMonth() + 1).padStart(2, "0"),
    M: date.getMonth() + 1,
    DD: String(date.getDate()).padStart(2, "0"),
    D: date.getDate(),
    HH: String(date.getHours()).padStart(2, "0"),
    H: date.getHours(),
    mm: String(date.getMinutes()).padStart(2, "0"),
    m: date.getMinutes(),
    ss: String(date.getSeconds()).padStart(2, "0"),
    s: date.getSeconds(),
  };
  let result = pattern;
  for (const [token, value] of Object.entries(tokens)) {
    result = result.replaceAll(token, String(value));
  }
  return result;
}

const _FORMATTERS = {
  number: (num, str, opts) =>
    num.toLocaleString(opts.locale ?? _DEFAULT_LOCALE, {
      minimumFractionDigits: opts.decimals ?? (opts[_SMART_NUMBER] ? 0 : 2),
      maximumFractionDigits: opts.decimals ?? 2,
      useGrouping: opts.thousands !== false,
    }),
  currency: (num, str, opts) =>
    new Intl.NumberFormat(opts.locale ?? _DEFAULT_LOCALE, {
      style: "currency",
      currency: opts.currency || "USD",
      minimumFractionDigits: opts.decimals ?? 2,
      maximumFractionDigits: opts.decimals ?? 2,
      useGrouping: opts.thousands !== false,
    }).format(num),
  percent: (num, str, opts) => {
    const alreadyPercent = opts.type === "percentage" || opts.type === "percent";
    const factor = alreadyPercent ? 1 : opts.factor !== false ? 100 : 1;
    return `${(num * factor).toFixed(opts.decimals ?? 0)}%`;
  },
  scientific: (num, str, opts) => num.toExponential(opts.decimals ?? 2),
  accounting: (num, str, opts) => {
    const magnitude = new Intl.NumberFormat(opts.locale ?? _DEFAULT_LOCALE, {
      style: "currency",
      currency: opts.currency || "USD",
    }).format(Math.abs(num));
    return num < 0 ? `(${magnitude})` : magnitude;
  },
  abbreviated: (num, str, opts) => {
    const abs = Math.abs(num);
    const decimals = opts.decimals ?? 1;
    const bucket = _ABBREV.find(([min]) => abs >= min);
    const scaled = bucket
      ? (num / bucket[0]).toFixed(decimals) + bucket[1]
      : abs >= (opts.threshold ?? 1000)
        ? (num / 1e3).toFixed(decimals) + "K"
        : num.toFixed(decimals);
    return (opts.prefix || "") + scaled + (opts.suffix || "");
  },
  millions: (num, str, opts) => (opts.prefix || "") + (num / 1e6).toFixed(opts.decimals ?? 2) + (opts.suffix !== false ? "M" : ""),
  billions: (num, str, opts) => (opts.prefix || "") + (num / 1e9).toFixed(opts.decimals ?? 2) + (opts.suffix !== false ? "B" : ""),
  trillions: (num, str, opts) => (opts.prefix || "") + (num / 1e12).toFixed(opts.decimals ?? 2) + (opts.suffix !== false ? "T" : ""),
  filesize: (num, str, opts) => {
    const bySize = {
      true: () => "0 B",
      false: () => {
        const base = opts.binary ? 1024 : 1000;
        const units = opts.binary ? _SIZE_BINARY : _SIZE_DECIMAL;
        const exponent = Math.floor(Math.log(num) / Math.log(base));
        return `${(num / base ** exponent).toFixed(opts.decimals ?? 2)} ${units[exponent]}`;
      },
    };
    return bySize[num === 0]();
  },
  duration: (num, str, opts) => {
    const secs = Math.abs(num);
    const parts = {
      d: Math.floor(secs / 86400),
      h: Math.floor((secs % 86400) / 3600),
      m: Math.floor((secs % 3600) / 60),
      s: Math.floor(secs % 60),
    };
    const requested = opts.durationFormat || "short";
    const render = _DURATION[_DURATION_ALIAS[requested] ?? requested] ?? _DURATION.clock;
    return render(parts);
  },
  fraction: (num, str, opts) => {
    const den = opts.denominator ?? bestDenominator(num);
    const numerator = Math.round(num * den);
    const whole = Math.floor(numerator / den);
    const remainder = numerator % den;
    const byFraction = {
      whole: () => String(whole),
      proper: () => `${remainder}/${den}`,
      mixed: () => `${whole} ${remainder}/${den}`,
    };
    return byFraction[remainder === 0 ? "whole" : whole === 0 ? "proper" : "mixed"]();
  },
  // genX's `compact` asked Intl for a `compact-short`/`compact-long` notation, which is not a valid Intl
  // notation, so the call always threw and fell back to `abbreviated` with no suffix. The observable
  // behaviour is therefore abbreviated-without-suffix (the `long` option has no effect); that is
  // reproduced directly here rather than carrying the dead Intl attempt and its catch.
  compact: (num, str, opts) => _FORMATTERS.abbreviated(num, str, { ...opts, suffix: "" }),
  date: (num, str, opts, date) => {
    const df = opts.dateFormat || opts.format || "short";
    const byStyle = {
      iso: () => date.toISOString().split("T")[0],
      custom: () => formatCustomDate(date, opts.pattern),
      locale: () => date.toLocaleDateString(opts.locale ?? _DEFAULT_LOCALE, _DATE_OPTS[df] ?? _DATE_OPTS.short),
    };
    return byStyle[df === "iso" ? "iso" : df === "custom" && opts.pattern ? "custom" : "locale"]();
  },
  time: (num, str, opts, date) => {
    const tf = opts.timeFormat || "short";
    const hour12 = opts.hour12 !== false && !tf.includes("24");
    const style = tf.replace("-24", "");
    const clockDate = {
      true: () => _TIME_ONLY.test(str) ? toDate(`1970-01-01T${str.replace(/^\d(?=:)/, "0$&")}`) : null,
      false: () => date,
    };
    const timeDate = clockDate[_CLOCK_TEXT.test(str)]();
    return timeDate === null ? str
      : timeDate.toLocaleTimeString(opts.locale ?? _DEFAULT_LOCALE, (_TIME_OPTS[style] ?? _TIME_OPTS.short)(hour12));
  },
  datetime: (num, str, opts, date) => date.toLocaleString(opts.locale ?? _DEFAULT_LOCALE),
  relative: (num, str, opts, date) => {
    const diffSec = Math.floor((opts.now - date) / 1000);
    const byDirection = {
      true: () => {
        const absSec = -diffSec;
        for (const [, per, unit] of [_FUTURE.find(([min]) => absSec >= min)].filter(Boolean)) {
          const count = Math.floor(absSec / per);
          return `in ${count} ${unit}${count > 1 ? "s" : ""}`;
        }
        return "in a moment";
      },
      false: () => {
        for (const [, per, unit] of [_PAST.find(([max]) => diffSec < max)].filter(Boolean)) {
          const render = {
            true: () => "just now",
            false: () => {
              const count = Math.floor(diffSec / per);
              return `${count} ${unit}${count > 1 ? "s" : ""} ago`;
            },
          };
          return render[unit === null]();
        }
        const years = Math.floor(diffSec / _SECONDS_PER_YEAR);
        return `${years} year${years > 1 ? "s" : ""} ago`;
      },
    };
    return byDirection[diffSec < 0]();
  },
  uppercase: (num, str) => str.toUpperCase(),
  lowercase: (num, str) => str.toLowerCase(),
  capitalize: (num, str) => str.replace(/\b\w/g, (letter) => letter.toUpperCase()),
  trim: (num, str) => str.trim(),
  truncate: (num, str, opts) => {
    const length = opts.length ?? 50;
    const suffix = opts.suffix || "...";
    return str.length <= length ? str : str.slice(0, length - suffix.length) + suffix;
  },
  phone: (num, str, opts) => {
    const pf = opts.phoneFormat || "us";
    const trimmed = str.trim();
    const byPrefix = {
      true: () => {
        const normalized = (trimmed.startsWith("00") ? `+${trimmed.slice(2)}` : trimmed).replace(/\s+/g, " ");
        const digits = normalized.replace(/\D/g, "");
        const us = digits.startsWith("1") && digits.length === 11 && _US_PHONE.has(pf);
        return us ? _PHONE[pf](digits.slice(1)) : normalized;
      },
      false: () => {
        const raw = str.replace(/\D/g, "");
        const digits = raw.length === 11 && raw.startsWith("1") ? raw.slice(1) : raw;
        return digits.length === 10 ? _PHONE[pf]?.(digits) ?? str : str;
      },
    };
    return byPrefix[trimmed.startsWith("+") || trimmed.startsWith("00")]();
  },
  ssn: (num, str, opts) => {
    const clean = str.replace(/\D/g, "");
    const byLength = {
      true: () => opts.mask !== false ? `***-**-${clean.slice(-4)}` : `${clean.slice(0, 3)}-${clean.slice(3, 5)}-${clean.slice(5)}`,
      false: () => str,
    };
    return byLength[clean.length === 9]();
  },
  creditcard: (num, str, opts) => {
    const clean = str.replace(/\D/g, "");
    const byLength = {
      true: () => opts.mask !== false ? `****-****-****-${clean.slice(-4)}` : clean.match(/.{1,4}/g).join("-"),
      false: () => str,
    };
    return byLength[clean.length >= 12]();
  },
};

const _SMART_CURRENCIES = {
  "£": "GBP", pounds: "GBP", pound: "GBP", gbp: "GBP",
  "€": "EUR", euros: "EUR", euro: "EUR", eur: "EUR",
  "¥": "JPY", yen: "JPY", jpy: "JPY",
};
const _SMART_CURRENCY_MARKER = /[$£€¥]|\b(?:dollars?|usd|euros?|eur|pounds?|gbp|yen|jpy)\b/i;
const _SMART_FORMATS = {
  currency: (str, opts) => {
    const marker = str.match(_SMART_CURRENCY_MARKER)[0].toLowerCase();
    const currency = opts.currency ?? _SMART_CURRENCIES[marker];
    const decimals = opts.decimals ?? (currency === "JPY" ? 0 : 2);
    return format("currency", str.replace(/[^\d.]/g, ""), { ...opts, currency, decimals });
  },
  number: (str, opts) => format("number", str.replaceAll(",", ""), { ...opts, [_SMART_NUMBER]: true }),
  date: (str, opts) => format("date", str, { ...opts, dateFormat: opts.dateFormat ?? "medium" }),
  phone: (str, opts) => format("phone", str, opts),
};

function validPrecision(value) {
  const numeric = typeof value === "string" && value.trim() !== "" ? Number(value) : value;
  return value == null || (Number.isInteger(numeric) && numeric >= 0 && numeric <= 100);
}

export function format(type, value, opts = {}) {
  const converted = opts.type ? convert(value, opts.type) : value;
  const str = String(converted);
  const isSmart = type === "smart";
  const resolved = isSmart ? detect(str).type : type;
  const validOptions = (!_PRECISION_FORMATS.has(resolved) || validPrecision(opts.decimals))
    && (!_CURRENCY_FORMATS.has(resolved) || _CURRENCY_CODE.test(String(opts.currency || "USD")));
  for (const detectedFormat of [resolved].filter(() => isSmart && validOptions)) {
    return _SMART_FORMATS[detectedFormat]?.(str, { ...opts, type: undefined }) ?? str;
  }
  const formatter = validOptions && Object.hasOwn(_FORMATTERS, type) ? _FORMATTERS[type] : undefined;
  for (const render of [formatter].filter((candidate) => candidate !== undefined)) {
    const num = toNumber(str);
    for (const validNumber of [num].filter((parsed) => !(_NUMERIC.has(type) && parsed === null))) {
      // Date conversions round-trip through their string form without losing displayed precision.
      const date = toDate(str);
      for (const validDate of [date].filter((parsed) => !(_TEMPORAL.has(type) && parsed === null))) {
        return render(validNumber, str, opts, validDate);
      }
    }
  }
  return str;
}

// The vocabulary honest-format recognizes, exposed as data for the manifest (spec §5.4). Each set is
// derived from a dispatch table so it cannot drift from what format() actually handles. `smart` is a
// valid hf-format value resolved by detection before dispatch; the -24 time
// styles and the human/compact duration aliases are accepted values that resolve to a base entry.
export const FORMAT_NAMES = [...Object.keys(_FORMATTERS), "smart"];
export const PHONE_FORMATS = Object.keys(_PHONE);
export const DATE_FORMATS = [...Object.keys(_DATE_OPTS), "iso", "custom"];
export const TIME_FORMATS = [...Object.keys(_TIME_OPTS), "short-24", "medium-24", "long-24"];
export const DURATION_FORMATS = [...Object.keys(_DURATION), "human", "compact"];
