// Lumio mascot — a recognizable brand element, never distorted (usage rules in
// /app/design_guidelines.json: fixed-height object-contain, no stretching).
const MOODS = {
  waving: "/lumio/lumio-excited.png",
  thinking: "/lumio/lumio-thinking.png",
  celebrating: "/lumio/lumio-celebrating.png",
  excited: "/lumio/lumio-excited.png",
  focused: "/lumio/lumio-focused.png",
  confused: "/lumio/lumio-confused.png",
  building: "/lumio/lumio-building.png",
  shipping: "/lumio/lumio-shipping.png",
  heroPoint: "/lumio/lumio-hero-point.png",
  heroScene: "/lumio/lumio-hero-scene.png",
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
