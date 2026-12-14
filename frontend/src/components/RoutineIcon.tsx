import { Circle } from "lucide-react";
import { ICON_COMPONENTS } from "./icons";

export function RoutineIcon({ name, size = 20 }: { name: string; size?: number }) {
  const Icon = ICON_COMPONENTS[name] ?? Circle;
  return <Icon size={size} aria-hidden="true" />;
}
