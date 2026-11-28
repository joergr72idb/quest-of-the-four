// Quest of the Four - shared by /map and /chronicle: theme, tiles (from the theme's tiles.txt)
// and drawing them. The browser screens use the same artwork as the retro clients.
"use strict";

const Q = {
  theme: null,
  tiles: null,
  cache: {},
  TILE_NAMES: ["grass", "wall", "swamp", "forest", "mountain", "moongate", "shrine", "altar",
               "home", "home", "home", "home"],

  async load() {
    this.theme = await (await fetch("/api/theme")).json();
    this.tiles = await (await fetch("/api/tiles")).json();
    this.cache = {};
  },

  house(slot) { return this.theme.houses[slot - 1]; },
  colour(slot) { return this.theme.house_colours[slot - 1]; },

  // a tile as a small canvas (16x8 or 8x8 pixels); "*" in tiles.txt = the colour of `slot`;
  // bare = without the background (for scenes: a mountain against the sky)
  sprite(name, slot, bare) {
    const key = name + "/" + (slot || 0) + (bare ? "/bare" : "");
    if (this.cache[key]) return this.cache[key];
    const t = this.tiles[name];
    if (!t) return null;
    const c = document.createElement("canvas");
    c.width = t.width; c.height = 8;
    const g = c.getContext("2d");
    const col = v => v === "*" ? (slot ? this.colour(slot) : "#999") : v;
    if (t.bg !== "-" && !bare) { g.fillStyle = col(t.bg); g.fillRect(0, 0, t.width, 8); }
    t.rows.forEach((row, y) => {
      for (let x = 0; x < row.length; x++) {
        if (row[x] === ".") continue;
        const ink = row[x] === "X" ? t.ink : t.ink2;
        if (ink === "-") continue;
        g.fillStyle = col(ink);
        g.fillRect(x, y, 1, 1);
      }
    });
    return (this.cache[key] = c);
  },

  // a map tile by its ID (0x08-0x0B: home floor in the house colour)
  tileSprite(id) {
    const name = this.TILE_NAMES[id];
    return name ? this.sprite(name, name === "home" ? id - 7 : 0) : null;
  },

  // draws a sprite into a w x h box (pixel art: no smoothing)
  draw(g, spr, x, y, w, h) {
    if (!spr) return;
    g.imageSmoothingEnabled = false;
    g.drawImage(spr, x, y, w, h);
  },
};
