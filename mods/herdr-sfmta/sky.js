// The sky phase from the real clock and the weather from NWS observations at SFO. Pure.
// Same rules as the Athena Shipping Lane (qa-site line.py normalize_reading, line-port.js lightAt).

export const PHASES = ["night", "dawn", "day", "golden", "dusk"];
const RAD = Math.PI / 180;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

export function lightAt(now, lat = 37.7749) {
  const year = now.getFullYear();
  const N = Math.floor((Date.UTC(year, now.getMonth(), now.getDate()) - Date.UTC(year, 0, 0)) / 86_400_000);
  const decl = 23.44 * Math.sin((360 / 365) * (284 + N) * RAD);
  const half = Math.acos(-Math.tan(lat * RAD) * Math.tan(decl * RAD)) / RAD / 15;
  const noon = 12 + (now.getTimezoneOffset() !== new Date(year, 0, 1).getTimezoneOffset() ? 1 : 0);
  const sunrise = (noon - half) * 60, sunset = (noon + half) * 60;
  const minute = now.getHours() * 60 + now.getMinutes() + now.getSeconds() / 60;
  let phase = "night";
  for (const [at, next] of [[sunrise - 45, "dawn"], [sunrise + 30, "day"], [sunset - 75, "golden"], [sunset - 10, "dusk"], [sunset + 45, "night"]])
    if (minute >= at) phase = next;
  const nightLen = 1440 - sunset + sunrise;
  const nightFrac = minute >= sunset ? (minute - sunset) / nightLen : minute < sunrise ? (minute + 1440 - sunset) / nightLen : 0;
  const lunar = ((((now.getTime() - Date.UTC(2000, 0, 6, 18, 14)) / (29.530588853 * 86_400_000)) % 1) + 1) % 1;
  return { phase, sun: (minute - sunrise) / (sunset - sunrise), moon: Math.round(lunar * 8) % 8, nightFrac };
}

const CLOUD = { CLR: 0, SKC: 0, FEW: 0.25, SCT: 0.5, BKN: 0.75, OVC: 1, VV: 1 };

// shortcut: snow, sleet and hail draw as rain; add a flake overlay if San Francisco ever needs it.
export function normalizeReading(obs) {
  try {
    const p = obs.properties;
    const observedAt = Date.parse(p.timestamp);
    const layers = p.cloudLayers ?? [];
    const text = p.textDescription ?? "";
    if (Number.isNaN(observedAt) || !(text || layers.length)) return null;
    const tokens = (p.presentWeather ?? []).flatMap((w) => (w.rawString ?? "").split(/\s+/).filter(Boolean));
    const here = tokens.filter((t) => !t.startsWith("VC"));
    const wet = here.filter((t) => ["RA", "DZ", "SH", "SN", "SG", "GR", "GS", "PL", "IC", "UP"].some((c) => t.includes(c)));
    const has = (list, ...codes) => list.some((t) => codes.some((c) => t.includes(c)));
    const vis = p.visibility?.value;
    const num = typeof vis === "number";
    const fog = has(here, "FG") ? 1
      : has(here, "BR") ? (num ? clamp((10000 - vis) / 9000, 0.35, 1) : 0.5)
      : num && vis < 5000 && !wet.length && !has(here, "HZ", "FU", "DU", "SA") ? 0.3 : 0;
    const thin = (clear) => (num ? clamp((clear - vis) / 8000, 0.5, 1) : 0.7);
    const low = Math.max(0, ...layers.map((l) => {
      if (!["BKN", "OVC", "VV"].includes(l.amount)) return 0;
      const base = l.base?.value;
      return typeof base === "number" ? clamp((450 - base) / 250, 0, 1) : l.amount === "VV" ? 1 : 0;
    }));
    return {
      observedAt, text,
      kind: has(wet, "DZ") && !has(wet, "RA", "SH") ? "drizzle" : "rain",
      cloud: Math.max(0, ...layers.map((l) => CLOUD[l.amount] ?? 0)),
      low, fog,
      haze: has(here, "HZ", "DU", "SA") ? thin(12000) : 0,
      smoke: has(here, "FU") ? thin(10000) : 0,
      rain: Math.max(0, ...wet.map((t) => (t.startsWith("-") ? 0.35 : t.startsWith("+") ? 1 : 0.65))),
      thunder: has(tokens, "TS") ? 1 : 0,
    };
  } catch {
    return null;
  }
}

export const fresh = (reading, now) => (reading && now - reading.observedAt < 3 * 3_600_000 ? reading : null);
export const CLEAR = { kind: "rain", cloud: 0, low: 0, fog: 0, haze: 0, smoke: 0, rain: 0, thunder: 0 };
