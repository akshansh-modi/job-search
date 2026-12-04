/**
 * inbox-facets.mjs — free labels for an inbox row: the job site it came from, the
 * region it is in, and the experience floor the scanner read from the JD.
 *
 * Pure (text in, labels out) so `node --test` runs the real functions. Nothing
 * here scores or ranks a role; it only names what the row already says.
 */

// [id, label, registrable domains]. Job sites first, then the ATS hosts.
/** @type {[string, string, string[]][]} */
const SITES = [
  ["naukri", "Naukri", ["naukri.com"]],
  ["linkedin", "LinkedIn", ["linkedin.com"]],
  ["indeed", "Indeed", ["indeed.com"]],
  ["instahyre", "Instahyre", ["instahyre.com"]],
  ["remote-board", "Remote board", ["himalayas.app", "remotive.com", "weworkremotely.com", "workingnomads.com", "jobicy.com", "jobspresso.co"]],
  ["greenhouse", "Greenhouse", ["greenhouse.io"]],
  ["lever", "Lever", ["lever.co"]],
  ["ashby", "Ashby", ["ashbyhq.com"]],
  ["workday", "Workday", ["myworkdayjobs.com", "workday.com"]],
];
export const SITE_ORDER = SITES.map(([id]) => id);
/** @type {Record<string, string>} */
export const SITE_LABEL = Object.fromEntries(SITES.map(([id, label]) => [id, label]));

/** Which job site or ATS a posting URL lives on; null for an employer's own site.
 *  Matches the domain at a dot boundary, so "naukri.com.evil.io" is not Naukri.
 *  @param {string} url @returns {string | null} */
export function siteFromUrl(url) {
  let host = "";
  try {
    host = new URL(url).hostname.toLowerCase();
  } catch {
    return null;
  }
  for (const [id, , domains] of SITES) if (domains.some((d) => host === d || host.endsWith(`.${d}`))) return id;
  return null;
}

// [id, label, place names (case-insensitive), state codes as Indeed writes them ("KA, India")].
// ponytail: India metros only, in a table. Add a row for another city or country.
/** @type {[string, string, RegExp, RegExp | null][]} */
const REGIONS = [
  ["remote", "Remote", /\bremote\b|work from home|\bwfh\b|worldwide|anywhere|\bglobal\b|\bapac\b|asia[- ]pacific/i, null],
  ["ncr", "Delhi NCR", /gurugram|gurgaon|noida|delhi|faridabad|ghaziabad|haryana|uttar pradesh|\bncr\b/i, /\b(HR|UP|DL), India/],
  ["bengaluru", "Bengaluru", /bengaluru|bangalore|karnataka/i, /\bKA, India/],
  ["hyderabad", "Hyderabad", /hyderabad|telangana/i, /\b(TS|TG), India/],
  ["mumbai-pune", "Mumbai / Pune", /mumbai|pune|thane|maharashtra/i, /\bMH, India/],
  ["chennai", "Chennai", /chennai|tamil nadu/i, /\bTN, India/],
];
export const REGION_ORDER = REGIONS.map(([id]) => id);
/** @type {Record<string, string>} */
export const REGION_LABEL = Object.fromEntries(REGIONS.map(([id, label]) => [id, label]));

/** Every region a location string names ("Bangalore, Gurgaon, India" is two).
 *  @param {string | undefined} location @returns {string[]} */
export function regionsFromLocation(location) {
  const text = location ?? "";
  return REGIONS.filter(([, , names, codes]) => names.test(text) || Boolean(codes?.test(text))).map(([id]) => id);
}

/** Lowest years a `yrs:` label states: "2+" is 2, "3-6" is 3, "6/8+" is 6.
 *  null for "none stated", "unread" or no label.
 *  @param {string | undefined} label @returns {number | null} */
export function minYears(label) {
  const m = /^\s*(\d{1,2})/.exec(label ?? "");
  return m ? Number(m[1]) : null;
}

export const EXPERIENCE_ORDER = ["0-2", "3-4", "5+", "unknown"];
/** @type {Record<string, string>} */
export const EXPERIENCE_LABEL = { "0-2": "0–2 yrs", "3-4": "3–4 yrs", "5+": "5+ yrs", unknown: "yrs not stated" };

/** @param {string | undefined} label @returns {"0-2" | "3-4" | "5+" | "unknown"} */
export function experienceBand(label) {
  const n = minYears(label);
  return n == null ? "unknown" : n <= 2 ? "0-2" : n <= 4 ? "3-4" : "5+";
}
