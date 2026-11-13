// The six-stage founder journey shared by the homepage and How it works.
export interface Stage {
  key: "discover" | "validate" | "strategize" | "build" | "launch" | "grow";
  num: string;
  title: string;
  copy: string;
  image: string;
  modules: string[];
  bg: string;
  fg: string;
  accent: string;
  word: string;
}

export const JOURNEY: Stage[] = [
  { key: "discover", num: "01", title: "Discover", copy: "Understand the market, customers, competitors and the opportunity around your idea.",
    image: "/lumio/cut/lumio-excited.webp", modules: ["Discover", "Business Brain"], bg: "#E5FF00", fg: "#0B0B0B", accent: "#6B3CFF", word: "rgba(255,255,255,.9)" },
  { key: "validate", num: "02", title: "Validate", copy: "Pressure-test the idea before investing months building the wrong thing.",
    image: "/lumio/cut/lumio-thinking.webp", modules: ["Validate", "Experiment tracker"], bg: "#FFFFFF", fg: "#0B0B0B", accent: "#6B3CFF", word: "rgba(107,60,255,.16)" },
  { key: "strategize", num: "03", title: "Strategize", copy: "Develop the business model, positioning, pricing and the strategy to get there.",
    image: "/lumio/cut/lumio-building.webp", modules: ["Strategy", "Financials"], bg: "#6B3CFF", fg: "#FFFFFF", accent: "#E5FF00", word: "rgba(229,255,0,.28)" },
  { key: "build", num: "04", title: "Build", copy: "Create the product, the brand and the business foundations — connected, not scattered across tabs.",
    image: "/lumio/cut/lumio-focused.webp", modules: ["Brand & Product", "Financials"], bg: "#0B0B0B", fg: "#FFFFFF", accent: "#E5FF00", word: "rgba(229,255,0,.85)" },
  { key: "launch", num: "05", title: "Launch", copy: "Turn the plan into an actionable launch with a timeline, checklist and owned tasks.",
    image: "/lumio/cut/lumio-shipping.webp", modules: ["Launch", "Tasks"], bg: "#FF7A00", fg: "#0B0B0B", accent: "#FFFFFF", word: "rgba(255,255,255,.35)" },
  { key: "grow", num: "06", title: "Grow", copy: "Track goals and progress, and decide the next important move — every Monday, with your digest.",
    image: "/lumio/cut/lumio-celebrating.webp", modules: ["Dashboard", "Goals", "Monday digest"], bg: "#F8F7EE", fg: "#0B0B0B", accent: "#6B3CFF", word: "rgba(182,255,0,.9)" },
];
