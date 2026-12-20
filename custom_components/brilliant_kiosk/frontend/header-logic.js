// The Brilliant header card's decisions, kept free of the DOM so node --test can check them.
// Mirrors native/Hero.qml (clock, condition) and native/Sky.qml (sky colours): keep them in step.

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
  "September", "October", "November", "December"];
const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

const COND_ICON = {
  "clear-night": "weather-night", cloudy: "weather-cloudy", exceptional: "alert-circle-outline",
  fog: "weather-fog", hail: "weather-hail", lightning: "weather-lightning",
  "lightning-rainy": "weather-lightning-rainy", partlycloudy: "weather-partly-cloudy",
  pouring: "weather-pouring", rainy: "weather-rainy", snowy: "weather-snowy",
  "snowy-rainy": "weather-snowy-rainy", sunny: "weather-sunny", windy: "weather-windy",
  "windy-variant": "weather-windy-variant",
};
const COND_TEXT = {
  "clear-night": "Clear", partlycloudy: "Partly cloudy", "lightning-rainy": "Storms",
  "snowy-rainy": "Sleet", "windy-variant": "Windy", exceptional: "Alert",
};

/** Sun elevation (degrees) below which it is night, and above which it is full day. */
const NIGHT_BELOW = -6;
const DAY_ABOVE = 6;

/** Condition group -> phase -> [top, bottom] gradient colours (Sky.qml's palettes). */
const PALETTES = {
  clear: { day: ["#164a7d", "#2a6aa3"], dawn: ["#3a3f73", "#b0645a"], dusk: ["#2b2f63", "#a3504a"], night: ["#060b1f", "#14204a"] },
  cloud: { day: ["#344859", "#4f6577"], dawn: ["#3c3f58", "#7d6366"], dusk: ["#33364f", "#6e5257"], night: ["#0d1119", "#232b38"] },
  rain: { day: ["#2a3a4a", "#465a6c"], dawn: ["#2b2f43", "#5a4f58"], dusk: ["#262a3d", "#4f4450"], night: ["#0a0e14", "#1b2430"] },
  storm: { day: ["#1e2432", "#3a4152"], dawn: ["#1f2030", "#46394a"], dusk: ["#1b1c2b", "#3f3242"], night: ["#07080d", "#161a26"] },
  snow: { day: ["#3e5266", "#5c7387"], dawn: ["#4a4d66", "#8a7a86"], dusk: ["#40435c", "#7a6a78"], night: ["#141a26", "#2c3646"] },
  fog: { day: ["#47515c", "#5f6a75"], dawn: ["#4e4e5c", "#867a7c"], dusk: ["#46465a", "#786a70"], night: ["#15181d", "#2b3038"] },
};

/** "1:49": 12-hour time without AM/PM, as the panel's clock shows it. */
export function clockText(d) {
  return `${d.getHours() % 12 || 12}:${String(d.getMinutes()).padStart(2, "0")}`;
}

/** "Thursday, December 10". */
export function dateText(d) {
  return `${DAYS[d.getDay()]}, ${MONTHS[d.getMonth()]} ${d.getDate()}`;
}

/** Short label for a weather condition ("Partly cloudy"), as on the panel. */
export function condText(s) {
  return COND_TEXT[s] || (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");
}

/** mdi icon for a weather condition; cloudy when unknown. */
export function condIcon(s) {
  return `mdi:${COND_ICON[s] || "weather-cloudy"}`;
}

/** "night", "dawn", "dusk" or "day" from sun.sun's state object. */
export function skyPhase(sun) {
  if (!sun || !sun.attributes) return "day";
  const e = sun.attributes.elevation;
  if (e === undefined) return sun.state === "below_horizon" ? "night" : "day";
  if (e < NIGHT_BELOW) return "night";
  if (e < DAY_ABOVE) return sun.attributes.rising ? "dawn" : "dusk";
  return "day";
}

function group(c) {
  if (c === "sunny" || c === "clear-night") return "clear";
  if (c === "rainy" || c === "pouring") return "rain";
  if (c === "lightning" || c === "lightning-rainy" || c === "exceptional") return "storm";
  if (c === "snowy" || c === "snowy-rainy" || c === "hail") return "snow";
  if (c === "fog") return "fog";
  return "cloud";
}

/** [top, bottom] sky gradient for the weather condition and the sun. */
export function skyColors(condition, sun) {
  const phase = skyPhase(sun);
  return PALETTES[group(condition)][phase === "day" && condition === "clear-night" ? "night" : phase];
}

/** Today's high from a daily forecast list, rounded; null when there is none. */
export function todayHigh(forecast) {
  return forecast && forecast.length ? Math.round(forecast[0].temperature) : null;
}
