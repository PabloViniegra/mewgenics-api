import type { Shape } from "./slots";

/** What the pocket of each resource holds, in a 40 by 40 box. */
export const resources: Record<string, Shape[]> = {
  abilities: [
    { tone: "plain", d: "M3 26C1 15 7 6 16 2C12 9 10 18 3 26zM12 35C8 21 15 9 27 4C22 14 20 25 12 35zM24 38C20 28 26 17 37 12C32 20 32 29 24 38z" },
  ],
  items: [
    { tone: "lavender", d: "M17 15C14 11 13 8 9 5C14 4 18 5 20 8C23 4 27 3 31 5C28 8 26 11 25 15z" },
    { tone: "plain", d: "M7 16C14 13 27 13 33 16L32 34C25 38 15 38 8 34z" },
    { tone: "line", d: "M7 16C14 20 26 20 33 16M8 27C15 30 25 30 32 27" },
  ],
  "item-sets": [
    { tone: "green", d: "M21 4L33 5L32 20C36 23 39 27 36 31C31 34 25 30 21 26z" },
    { tone: "green", d: "M6 7L18 6L18 23C22 26 25 30 22 34C16 37 9 33 5 28z" },
    { tone: "line", d: "M6 13L18 12" },
  ],
  classes: [
    { tone: "lavender", d: "M9 29C12 20 14 12 16 7C20 2 28 3 33 9C28 8 26 10 26 13C28 19 30 24 31 29z" },
    { tone: "yellow", d: "M11 23C17 26 24 26 30 23L31 29C24 32 16 32 9 29z" },
    { tone: "line", d: "M2 30C12 37 28 37 38 30" },
  ],
  enemies: [
    { tone: "line", d: "M10 18L3 13M9 25L2 26M12 31L6 36M30 18L37 13M31 25L38 26M28 31L34 36M16 9L12 3M24 9L28 3" },
    { tone: "red", d: "M20 8C29 8 32 16 32 23C32 31 27 36 20 36C13 36 8 31 8 23C8 16 11 8 20 8z" },
    { tone: "plain", d: "M12 17L19 20C18 25 12 24 12 17zM28 17L21 20C22 25 28 24 28 17z" },
    { tone: "line", d: "M15 30L18 28L20 30L22 28L25 30" },
  ],
  mutations: [
    { tone: "lavender", d: "M11 24C12 17 28 17 30 24C33 31 28 36 20 35C12 36 8 31 11 24zM5 19C2 14 7 10 10 14C12 18 8 22 5 19zM13 11C11 5 17 3 19 8C20 13 15 15 13 11zM23 9C23 3 30 4 29 10C28 14 22 14 23 9zM32 15C35 11 39 15 36 19C33 22 30 18 32 15z" },
    { tone: "plain", d: "M13 27C16 22 25 22 28 27C24 32 17 32 13 27z" },
    { tone: "line", d: "M20.5 27L20.6 27.4" },
  ],
  disorders: [
    { tone: "plain", d: "M9 32C4 26 3 14 11 8C19 2 32 5 35 14C37 21 34 25 30 28L30 36L14 36z" },
    { tone: "line", d: "M20 18C22 17 23 20 21 21C17 23 14 19 16 15C19 11 26 13 27 18C27 24 21 27 16 25" },
  ],
  "status-effects": [
    { tone: "red", d: "M17 4C21 12 29 18 28 26C27 33 22 36 16 36C9 35 5 30 7 23C9 16 15 12 17 4z" },
    { tone: "plain", d: "M32 9C34 13 37 15 36 18C35 21 30 21 29 18C28 15 31 13 32 9z" },
    { tone: "line", d: "M12 25C12 28 14 30 16 30" },
  ],
};
