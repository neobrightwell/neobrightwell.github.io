import React from "react";
import { Link } from "react-router-dom";
import { ARCHIVE } from "@/constants/testIds";
import { CrescentGlyph, StarMark } from "./Glyphs";
import { AtmosphereLayer } from "./AtmosphereLayer";

// Mapping from atmosphere value → wash + accent color for the archive door.
// Accepts new wash names, legacy album-slug aliases, and unknowns (fall back to blue).
// The visible tagline text is now the album's `subtitle` — no more hardcoded strings.
const WASH_CONFIG = {
  blue:       { wash: "blue",       accentColor: "rgba(127, 166, 199, 0.9)" },
  fire:       { wash: "fire",       accentColor: "rgba(208, 122, 58, 0.9)" },
  archive:    { wash: "archive",    accentColor: "rgba(123, 106, 154, 0.9)" },
  liberation: { wash: "liberation", accentColor: "rgba(199, 168, 106, 0.95)" },
  threshold:  { wash: "threshold",  accentColor: "rgba(199, 168, 106, 0.9)" },
  default:    { wash: "blue",       accentColor: "rgba(199, 194, 184, 0.7)" },
};
const ATMO_ALIASES = {
  "neon-rodeo": "blue",
  "an-american-reckoning": "fire",
  "we-didnt-survive-to-be-quiet": "archive",
  "burn-bright-stay-free": "liberation",
};
const resolveConfig = (atmo) => {
  const v = atmo || "default";
  if (WASH_CONFIG[v]) return WASH_CONFIG[v];
  return WASH_CONFIG[ATMO_ALIASES[v]] || WASH_CONFIG.default;
};

export const ArchiveDoor = ({ album, index = 0 }) => {
  const conf = resolveConfig(album.atmosphere);
  // Prefer the lightweight thumbnail on list grids; fall back to the full
  // image for legacy records that haven't been thumbnailed yet.
  const coverSrc = album.cover_thumbnail || album.cover_image_url;
  // wow moment: sequential illumination via animation-delay
  const style = { animationDelay: `${120 * index}ms` };
  return (
    <Link
      to={`/archive/${album.slug}`}
      data-testid={`${ARCHIVE.door}-${album.slug}`}
      className="group relative overflow-hidden rounded-2xl border border-border/70 bg-[hsl(var(--card))] p-6 sm:p-7 neo-illuminate transition-transform duration-300 hover:-translate-y-0.5 hover:border-[rgba(199,168,106,0.55)]"
      style={{ ...style, minHeight: "320px" }}
    >
      {coverSrc && (
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-cover bg-center opacity-[0.55] group-hover:opacity-[0.78] transition-opacity duration-500"
          style={{ backgroundImage: `url('${coverSrc}')` }}
        />
      )}
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-gradient-to-t from-[rgba(11,12,15,0.94)] via-[rgba(11,12,15,0.55)] to-[rgba(11,12,15,0.35)]"
      />
      <AtmosphereLayer grain wash={conf.wash} />
      <div className="relative z-10">
        <div
          className="flex items-center gap-2 mb-5"
          style={{ color: conf.accentColor }}
        >
          <StarMark size={10} />
          <span className="font-mono tracking-archival text-[10px]">
            {album.subtitle || "—"}
          </span>
        </div>
        <h3 className="font-serif text-3xl sm:text-4xl text-[rgba(231,224,214,0.97)] leading-[1.05] drop-shadow-[0_2px_12px_rgba(0,0,0,0.55)]">
          {album.title}
        </h3>
        <div className="mt-7 flex items-center justify-between">
          <span className="font-mono tracking-archival text-[10px] text-[rgba(199,194,184,0.6)]">
            {album.year || "—"}
          </span>
          <span className="flex items-center gap-1 font-mono tracking-archival text-[10px] text-[rgba(199,168,106,0.92)] group-hover:text-[rgba(199,168,106,1)]">
            Enter the room
            <span className="transition-transform group-hover:translate-x-1">→</span>
          </span>
        </div>
      </div>
      <div className="absolute right-5 top-5 text-[rgba(199,168,106,0.35)] group-hover:text-[rgba(199,168,106,0.75)] transition-colors">
        <CrescentGlyph size={36} withStar={false} />
      </div>
    </Link>
  );
};

export default ArchiveDoor;
