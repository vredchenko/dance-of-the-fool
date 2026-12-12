// The twelve plates (docs/design/IDENTITY.md): which page shows which, and how
// each is described to a reader who cannot see it. Files live in public/plates/.
// Nothing past Part 2 is drawn literally, so Parts 3 and 4 open on emblems.

export interface Plate {
  file: string;
  title: string;
  alt: string;
}

const plate = (file: string, title: string, alt: string): Plate => ({ file, title, alt });

export const heroPlate = plate(
  'poppy-seeds',
  'Two poppy seeds',
  'A mug at the edge of a dark table, one poppy seed glowing beside it and a dotted line running to a second seed far off in the dark.'
);

export const notFoundPlate = plate(
  'the-search',
  'The search',
  'A dark room at night: a lit doorway, a window onto the city, and an unfolded tablet glowing on the floor, an eye on its screen.'
);

// Keyed by part number: the plate over the opening of each part.
const partPlates: Record<number, Plate> = {
  1: plate(
    'room-nineteen',
    'Room nineteen',
    'A hotel room in the heat: sun through slatted blinds, bars of light across the floor, an air conditioner breathing hot air above a water cooler.'
  ),
  2: plate(
    'airlock',
    'Greetings, Ix-Chel',
    'An airlock hatch open onto white sun, three armed figures in helmets standing in it.'
  ),
  3: plate('jaguar-eyes', 'Woman with Jaguar Eyes', 'An emblem: a pair of ember eyes on a field of broken jaguar rosettes.'),
  4: plate('time-to-be-born', 'Time to Be Born', 'An emblem: a thin slit of ember light opening across a dark field of lines, a single point at its centre.'),
};

// Keyed by "part-chapter": plates over chapters that do not open a part.
const chapterPlates: Record<string, Plate> = {
  '1-2': plate('the-call', 'The call', 'A window onto the city at dawn, a ringing speaker on the wall, a clock and a steaming cup.'),
  '1-4': plate('tsunami', 'Tsunami', 'A gravicycle shooting through a glass tube above the city, a man below shading his eyes against the sun.'),
  '1-5': plate('dnipro', 'The Dnipro', 'The wide Dnipro at sunset over the drowned left bank, a half-sunk tower in the water and seagulls overhead.'),
  '1-6': plate('the-search', 'The search', 'A dark room at night: a lit doorway, a window onto the city, and an unfolded tablet glowing on the floor, an eye on its screen.'),
  '1-7': plate('the-bridge', 'The bridge', 'A hall built like the bridge of a liner: a great curved window onto an ember sky, a long console, a small figure far below.'),
  '2-28': plate('dead-city', 'The dead city', 'A city cut into a rock face under cold rain, its windows dark, a few small figures at its foot.'),
};

export function plateFor(part: number | undefined, chapter: number): Plate | undefined {
  if (part === undefined) return undefined;
  if (chapter === 1 && partPlates[part]) return partPlates[part];
  return chapterPlates[`${part}-${chapter}`];
}

export const plateSrc = (base: string, p: Plate) => `${base}plates/${p.file}.svg`;
