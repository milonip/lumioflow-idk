// Lumio mascot — a recognizable brand element, never distorted (usage rules in
// /app/design_guidelines.json: fixed-height object-contain, no stretching).
const MOODS = {
  waving: "/lumio/lumio-waving.webp",
  thinking: "/lumio/cut/lumio-thinking.webp",
  celebrating: "/lumio/cut/lumio-celebrating.webp",
  excited: "/lumio/cut/lumio-excited.webp",
  focused: "/lumio/cut/lumio-focused.webp",
  confused: "/lumio/cut/lumio-confused.webp",
  building: "/lumio/cut/lumio-building.webp",
  shipping: "/lumio/cut/lumio-shipping.webp",
  heroPoint: "/lumio/cut/lumio-hero-point.webp",
  heroScene: "/lumio/cut/lumio-hero-scene.webp",
} as const;

export type LumioMood = keyof typeof MOODS;

const SIZES = {
  xs: "h-8 w-8",
  sm: "h-12 w-12",
  md: "h-20 w-20",
  lg: "h-32 w-32",
  xl: "h-44 w-44 sm:h-56 sm:w-56",
} as const;

export default function Lumio({
  mood = "waving",
  size = "md",
  className = "",
  alt,
}: {
  mood?: LumioMood;
  size?: keyof typeof SIZES;
  className?: string;
  alt?: string;
}) {
  return (
    <img
      src={MOODS[mood]}
      alt={alt ?? `Lumio the co-founder, ${mood}`}
      draggable={false}
      className={`object-contain select-none ${SIZES[size]} ${className}`}
      loading="lazy"
    />
  );
}
