import { useEffect, useRef, useState } from "react";
import { Play } from "lucide-react";

type Chapter = { title: string; start: number };

const fmt = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;

/**
 * A quiet product video: poster with one play button, nothing loads until it is pressed, native controls
 * (with a captions toggle) once playing. With `chapters`, a list beside or below the video jumps to each one.
 */
export function ProductVideo({
  name,
  title,
  chapters = false,
  className,
}: {
  /** Base name of the files in /media/video, e.g. "sensios-overview". */
  name: string;
  /** Accessible name of the video. */
  title: string;
  chapters?: boolean;
  className?: string;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  const [started, setStarted] = useState(false);
  const [list, setList] = useState<Chapter[]>([]);
  const [duration, setDuration] = useState(0);
  const [now, setNow] = useState(0);
  const base = `/media/video/${name}`;

  useEffect(() => {
    if (!chapters) return;
    let live = true;
    fetch(`${base}.chapters.json`)
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => {
        if (live && j) {
          setList(j.chapters);
          setDuration(j.duration);
        }
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [base, chapters]);

  const play = (at?: number) => {
    const v = ref.current;
    if (!v) return;
    setStarted(true);
    if (at !== undefined) v.currentTime = at;
    void v.play().catch(() => {});
  };

  const current = list.reduce((acc, c, i) => (now >= c.start - 0.05 ? i : acc), 0);

  const video = (
    <div className="pv-frame relative overflow-hidden rounded-xl border border-line bg-[#070b14]">
      <video
        ref={ref}
        className="block aspect-video w-full"
        poster={`${base}-poster.jpg`}
        preload="none"
        playsInline
        controls={started}
        aria-label={title}
        onPlay={() => setStarted(true)}
        onTimeUpdate={(e) => setNow(e.currentTarget.currentTime)}
      >
        <source src={`${base}.mp4`} type="video/mp4" />
        <track kind="captions" src={`${base}.en.vtt`} srcLang="en" label="English" />
        <track kind="chapters" src={`${base}.chapters.vtt`} srcLang="en" label="Chapters" />
      </video>
      {!started && (
        <button
          type="button"
          onClick={() => play()}
          className="pv-play group absolute inset-0 grid place-items-center"
          aria-label={`Play: ${title}`}
        >
          <span className="grid size-16 place-items-center rounded-full bg-white/95 text-[#0b1220] shadow-[0_8px_30px_rgba(0,0,0,0.35)] transition-transform duration-300 group-hover:scale-105 group-focus-visible:scale-105 sm:size-20">
            <Play className="ml-1 size-7 fill-current sm:size-8" aria-hidden="true" />
          </span>
        </button>
      )}
    </div>
  );

  if (!chapters) return <div className={className}>{video}</div>;

  return (
    <div className={className}>
      {video}
      {list.length > 0 && (
        <nav aria-label="Video chapters" className="mt-4">
          <ol className="grid grid-cols-2 gap-x-6 gap-y-0.5 sm:grid-cols-3 lg:grid-cols-4">
            {list.map((c, i) => {
              const on = started && i === current;
              const end = list[i + 1]?.start ?? duration;
              return (
                <li key={c.title}>
                  <button
                    type="button"
                    onClick={() => play(c.start)}
                    aria-current={on ? "true" : undefined}
                    className={`flex w-full items-baseline gap-2 rounded-md px-2 py-1.5 text-left text-[13px] transition-colors hover:bg-subtle ${
                      on ? "font-semibold text-accent" : "text-muted hover:text-ink"
                    }`}
                  >
                    <span className="w-9 shrink-0 font-mono text-[11px] tabular-nums text-faint">{fmt(c.start)}</span>
                    <span className="min-w-0 flex-1 truncate">{c.title}</span>
                    <span className="sr-only">({Math.round(end - c.start)} seconds)</span>
                  </button>
                </li>
              );
            })}
          </ol>
        </nav>
      )}
    </div>
  );
}
