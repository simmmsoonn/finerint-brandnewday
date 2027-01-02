import type { Room } from "@/lib/progress";

/** The ducks' rooms on the Research screen, in their order. */
export const ROOMS: { room: Room; look: string; name: string }[] = [
  { room: "supervisor", look: "supervisor", name: "Supervisor" },
  { room: "finance", look: "finance", name: "Finance" },
  { room: "business", look: "business", name: "Business" },
  { room: "legal", look: "legal", name: "Legal" },
  { room: "goal", look: "gym", name: "Goal specialist" },
];
