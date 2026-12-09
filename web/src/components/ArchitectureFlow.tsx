// Architecture as a canvas flow (modelled on Ripple's DataFlow): robots on the site feed one site gateway that
// sits on the factory firewall; one outbound trunk joins it to the control plane, which serves operators,
// approvers, AI agents, scripts and the evidence store. Lines and moving particles are drawn on a canvas behind
// real, focusable nodes; hovering or focusing a node lights its path and explains it below.
import {
  Bot,
  Boxes,
  Cpu,
  Database,
  Fingerprint,
  Network,
  ShieldCheck,
  Sparkles,
  Terminal,
  Truck,
  Users,
  Workflow,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { cn } from "../lib/cn";

type FlowNode = { id: string; label: string; detail: string; icon: LucideIcon };

const ROBOTS: FlowNode[] = [
  { id: "ros2", label: "ROS 2 Lyrical & Jazzy", detail: "The primary ROS 2 releases, each robot through its own adapter.", icon: Bot },
  { id: "humble", label: "ROS 2 Humble", detail: "Supported for compatibility, through the same ROS 2 adapter.", icon: Bot },
  { id: "ros1", label: "ROS 1 Noetic", detail: "Runs in its own isolated container, so the rest of the platform never imports ROS 1 code.", icon: Boxes },
  { id: "vda", label: "VDA 5050 fleets", detail: "AGV and AMR fleets through a VDA 5050 v3 bridge. Interoperability only: safety stays with your controllers.", icon: Truck },
  { id: "iso", label: "ISO 21423 fleets", detail: "Fleets that speak ISO 21423:2026, through an interoperability bridge.", icon: Network },
  { id: "rmf", label: "Open-RMF", detail: "A bridge to Open-RMF fleet managers already running on the site.", icon: Workflow },
];

const OUTPUTS: FlowNode[] = [
  { id: "ops", label: "Operators", detail: "The web console: robots, missions, approvals, emergency stop and evidence in one place.", icon: Users },
  { id: "approve", label: "Human approvals", detail: "Risky missions wait for a person, who approves a SHA-256 digest of the exact command. Change one parameter and the approval is void.", icon: Fingerprint },
  { id: "agents", label: "AI agents", detail: "A governed MCP gateway. Agents act for a named user, within a risk ceiling, and can propose missions but never approve them.", icon: Sparkles },
  { id: "api", label: "Scripts & API", detail: "A REST API with scoped tokens for automation, under the same rules as the console.", icon: Terminal },
  { id: "audit", label: "Audit evidence", detail: "Every decision in a hash-chained log per organization, checkable at any time.", icon: ShieldCheck },
  { id: "telemetry", label: "Telemetry archive", detail: "MCAP recordings of what each robot did, for replay and simulation.", icon: Database },
];

const GATEWAY: FlowNode = {
  id: "gateway",
  label: "Site gateway",
  detail:
    "One per site, and it only dials out: no inbound port opens in the factory firewall. Before a step reaches a robot it checks tenant and site, the lease fencing token, live health with no E-stop, and speed and zone limits. Offline, it logs locally and replays later.",
  icon: Cpu,
};

const ENGINE = {
  id: "engine",
  label: "SensiOS control plane",
  detail:
    "In the Sensifai cloud or on your servers. Every mission is validated against policy, approved by a person when the risk requires it, run one per robot at a time, and recorded. Approved commands go back to the site in the gateway's own outbound connection.",
};

const TRUNK = {
  id: "trunk",
  label: "One outbound connection",
  detail:
    "The gateway opens a mutual-TLS connection out to the control plane. Events and results travel up in the request; approved commands come back down in the reply.",
};

const ALL = [...ROBOTS, ...OUTPUTS, GATEWAY, ENGINE, TRUNK];
const HINT = "Hover or tap any part of the flow to see what it does.";

// Line colours (r,g,b): robots on the site, events going up, commands coming down, what the control plane serves.
const C_SITE = "124,176,255";
const C_UP = "78,224,143";
const C_DOWN = "124,176,255";
const C_OUT = "45,212,191";

type Pt = [number, number];
type Path = { id: string; col: string; p: Pt[]; dots: number; speed: number; reverse?: boolean };

function bezier(a: Pt, b: Pt, vertical: boolean): Pt[] {
  const c1: Pt = vertical ? [a[0], (a[1] + b[1]) / 2] : [(a[0] + b[0]) / 2, a[1]];
  const c2: Pt = vertical ? [b[0], (a[1] + b[1]) / 2] : [(a[0] + b[0]) / 2, b[1]];
  const p: Pt[] = [];
  for (let i = 0; i <= 48; i++) {
    const t = i / 48;
    const u = 1 - t;
    p.push([
      u * u * u * a[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * b[0],
      u * u * u * a[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * b[1],
    ]);
  }
  return p;
}

export function ArchitectureFlow() {
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const engine = useRef<HTMLButtonElement>(null);
  const engineCol = useRef<HTMLDivElement>(null);
  const gateway = useRef<HTMLButtonElement>(null);
  const robotGroup = useRef<HTMLDivElement>(null);
  const outGroup = useRef<HTMLDivElement>(null);
  const nodes = useRef(new Map<string, HTMLElement>());
  const [active, setActive] = useState<string | null>(null);
  const activeRef = useRef<string | null>(null);
  activeRef.current = active;
  const redraw = useRef<() => void>(() => {});
  const clearTimer = useRef<number | undefined>(undefined);
  const enter = (id: string) => {
    window.clearTimeout(clearTimer.current);
    setActive(id);
  };
  const leave = () => {
    window.clearTimeout(clearTimer.current);
    clearTimer.current = window.setTimeout(() => setActive(null), 150);
  };

  useEffect(() => {
    const c = canvas.current;
    const root = wrap.current;
    const ctx = c?.getContext("2d");
    if (!c || !root || !ctx) return;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let paths: Path[] = [];
    let raf = 0;
    let visible = false;
    const t0 = performance.now();
    const emph = new Map<string, number>();
    const ease = (id: string, target: number) => {
      const v = emph.get(id) ?? target;
      const next = reduced ? target : v + (target - v) * 0.14;
      emph.set(id, Math.abs(next - target) < 0.002 ? target : next);
      return emph.get(id) ?? target;
    };

    // Which paths light up for the current selection.
    const isOn = (path: Path) => {
      const act = activeRef.current;
      if (!act) return true;
      if (act === path.id) return true;
      if (act === "gateway") return path.id === "trunk-up" || path.id === "trunk-down" || ROBOTS.some((r) => r.id === path.id) || path.id === "robots";
      if (act === "trunk") return path.id.startsWith("trunk");
      if (act === "engine") return path.id.startsWith("trunk") || OUTPUTS.some((o) => o.id === path.id) || path.id === "outputs";
      if (ROBOTS.some((r) => r.id === act)) return path.id === "robots" || path.id.startsWith("trunk");
      if (OUTPUTS.some((o) => o.id === act)) return path.id === "outputs" || path.id.startsWith("trunk");
      return false;
    };

    function layout() {
      if (!c || !root || !ctx) return;
      const dpr = Math.min(devicePixelRatio || 1, 2);
      const r = root.getBoundingClientRect();
      c.width = r.width * dpr;
      c.height = r.height * dpr;
      c.style.width = `${r.width}px`;
      c.style.height = `${r.height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const e = engine.current?.getBoundingClientRect();
      const g = gateway.current?.getBoundingClientRect();
      if (!e || !g) return;
      const ex = e.left + e.width / 2 - r.left;
      const ey = e.top + e.height / 2 - r.top;
      const er = e.width / 2;
      const gx = g.left + g.width / 2 - r.left;
      const gy = g.top + g.height / 2 - r.top;
      const gr = g.width / 2;
      const vertical = innerWidth < 1024; // matches the lg breakpoint of the layout below
      paths = [];

      if (vertical) {
        // Stacked: one trunk from the robots into the gateway, two lanes to the engine, one trunk to the outputs.
        const rg = robotGroup.current?.getBoundingClientRect();
        const og = outGroup.current?.getBoundingClientRect();
        const ec = engineCol.current?.getBoundingClientRect();
        if (!rg || !og || !ec) return;
        paths.push({ id: "robots", col: C_SITE, p: bezier([gx, rg.bottom - r.top + 6], [gx, gy - gr], true), dots: 4, speed: 0.0003 });
        paths.push({ id: "trunk-up", col: C_UP, p: bezier([gx - 5, gy + gr], [ex - 5, ey - er], true), dots: 4, speed: 0.00028 });
        paths.push({ id: "trunk-down", col: C_DOWN, p: bezier([gx + 5, gy + gr], [ex + 5, ey - er], true), dots: 4, speed: 0.00028, reverse: true });
        paths.push({ id: "outputs", col: C_OUT, p: bezier([ex, ec.bottom - r.top + 6], [ex, og.top - r.top - 6], true), dots: 4, speed: 0.0003 });
      } else {
        for (const n of ROBOTS) {
          const b = nodes.current.get(n.id)?.getBoundingClientRect();
          if (!b) continue;
          const nx = b.right - r.left;
          const ny = b.top + b.height / 2 - r.top;
          const ang = Math.atan2(ny - gy, nx - gx);
          paths.push({ id: n.id, col: C_SITE, p: bezier([nx, ny], [gx + gr * Math.cos(ang), gy + gr * Math.sin(ang)], false), dots: 3, speed: 0.00022 });
        }
        paths.push({ id: "trunk-up", col: C_UP, p: bezier([gx + gr, gy - 5], [ex - er, ey - 5], false), dots: 5, speed: 0.00026 });
        paths.push({ id: "trunk-down", col: C_DOWN, p: bezier([gx + gr, gy + 5], [ex - er, ey + 5], false), dots: 5, speed: 0.00026, reverse: true });
        for (const n of OUTPUTS) {
          const b = nodes.current.get(n.id)?.getBoundingClientRect();
          if (!b) continue;
          const nx = b.left - r.left;
          const ny = b.top + b.height / 2 - r.top;
          const ang = Math.atan2(ny - ey, nx - ex);
          paths.push({ id: n.id, col: C_OUT, p: bezier([ex + er * Math.cos(ang), ey + er * Math.sin(ang)], [nx, ny], false), dots: 3, speed: 0.00022 });
        }
      }
      draw(performance.now());
    }

    function draw(now: number) {
      if (!root || !ctx) return;
      const r = root.getBoundingClientRect();
      ctx.clearRect(0, 0, r.width, r.height);
      for (const path of paths) {
        const e = ease(path.id, isOn(path) ? 1 : 0);
        const sel = activeRef.current === path.id ? 1 : 0;
        ctx.beginPath();
        path.p.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
        ctx.lineWidth = 1.5 + sel;
        ctx.strokeStyle = `rgba(${path.col},${0.1 + 0.42 * e})`;
        ctx.stroke();
        if (reduced) continue;
        for (let k = 0; k < path.dots; k++) {
          let t = ((now - t0) * path.speed + k / path.dots + path.id.length * 0.07) % 1;
          if (path.reverse) t = 1 - t;
          const pt = path.p[Math.floor(t * (path.p.length - 1))];
          if (!pt) continue;
          const s = 3.5 + 1.5 * sel;
          ctx.fillStyle = `rgba(${path.col},${0.15 + 0.8 * e})`;
          ctx.fillRect(pt[0] - s / 2, pt[1] - s / 2, s, s);
        }
      }
    }

    const loop = (now: number) => {
      draw(now);
      if (visible && !reduced) raf = requestAnimationFrame(loop);
    };
    redraw.current = () => draw(performance.now());
    const io = new IntersectionObserver(([entry]) => {
      visible = !!entry?.isIntersecting;
      cancelAnimationFrame(raf);
      if (visible) raf = requestAnimationFrame(loop);
    });
    io.observe(root);
    const ro = new ResizeObserver(layout);
    ro.observe(root);
    layout();
    return () => {
      io.disconnect();
      ro.disconnect();
      cancelAnimationFrame(raf);
    };
  }, []);

  // Under reduced motion nothing animates, so redraw once when the selection changes.
  useEffect(() => {
    redraw.current();
  }, [active]);
  useEffect(() => () => window.clearTimeout(clearTimer.current), []);

  const selected = ALL.find((n) => n.id === active);
  const hover = (id: string) => ({
    onMouseEnter: () => enter(id),
    onMouseLeave: leave,
    onFocus: () => enter(id),
    onBlur: leave,
    onClick: () => enter(id),
    "aria-describedby": "arch-flow-detail",
  });

  const nodeButton = (n: FlowNode, side: "in" | "out") => {
    const on = active === n.id;
    const Icon = n.icon;
    return (
      <button
        key={n.id}
        type="button"
        ref={(el) => {
          if (el) nodes.current.set(n.id, el);
        }}
        {...hover(n.id)}
        aria-label={n.label}
        className={cn(
          "flex items-center gap-2.5 rounded-xl border bg-[#060b18]/70 p-1.5 text-left backdrop-blur-md transition-all duration-300 lg:w-full lg:px-2.5 lg:py-2",
          on ? "border-[#7cb0ff] shadow-[0_0_24px_rgb(124_176_255/0.3)]" : "border-white/12 hover:border-white/30",
          active && !on && "opacity-55",
          side === "in" ? "justify-center lg:justify-start" : "pr-3 lg:flex-row-reverse lg:pr-2.5 lg:text-right",
        )}
      >
        <span
          className={cn(
            "grid size-8 shrink-0 place-items-center rounded-lg",
            side === "in" ? "bg-[#1463f3]/25 text-[#a9caff]" : "bg-teal-400/15 text-teal-200",
          )}
        >
          <Icon className="size-4" aria-hidden="true" />
        </span>
        <span className={cn("min-w-0 flex-1 text-[13px] leading-tight font-semibold text-white", side === "in" && "hidden lg:block")}>
          {n.label}
        </span>
      </button>
    );
  };

  return (
    <figure className="m-0 grid gap-6 lg:gap-12" aria-label="SensiOS RobotOps architecture as a flow from robots to the control plane">
      <div ref={wrap} className="relative">
        <canvas ref={canvas} className="pointer-events-none absolute inset-0" aria-hidden="true" />
        <div className="relative grid justify-items-center gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.55fr)_minmax(0,0.8fr)_minmax(0,1fr)] lg:items-center lg:gap-0">
          {/* Zone 1: robots on the site. */}
          <div className="grid w-full gap-3">
            <span className="text-[11px] font-semibold tracking-[0.14em] text-white/50 uppercase">Zone 1 · On the site</span>
            <div ref={robotGroup} role="group" aria-label="Robots" className="grid grid-cols-6 gap-1.5 lg:grid-cols-1">
              {ROBOTS.map((n) => nodeButton(n, "in"))}
            </div>
          </div>

          {/* Zone 2: the site gateway, sitting on the factory firewall. */}
          <div className="relative grid w-full justify-items-center self-stretch">
            <span
              className="absolute top-1/2 left-0 h-0 w-full border-t border-dashed border-[#f6bd4a]/45 lg:top-0 lg:left-1/2 lg:h-full lg:w-0 lg:border-t-0 lg:border-l"
              aria-hidden="true"
            />
            <span className="relative z-[1] mb-3 self-start bg-[#040812] px-2 text-[10.5px] font-semibold tracking-[0.12em] whitespace-nowrap text-[#f6bd4a] uppercase lg:absolute lg:top-[-28px] lg:left-1/2 lg:mb-0 lg:-translate-x-1/2">
              Site firewall · outbound only
            </span>
            <div className="relative grid justify-items-center self-center lg:pt-[26px]">
              <button
                ref={gateway}
                type="button"
                {...hover("gateway")}
                aria-label={GATEWAY.label}
                className={cn(
                  "grid size-16 place-items-center rounded-full border bg-[#060b18] text-[#a9caff] transition-all duration-300 outline-none focus-visible:ring-2 focus-visible:ring-[#7cb0ff] lg:size-[72px]",
                  active === "gateway" ? "border-[#7cb0ff] shadow-[0_0_28px_rgb(124_176_255/0.35)]" : "border-white/20 hover:border-white/40",
                )}
              >
                <Cpu className="size-6" aria-hidden="true" />
              </button>
              <span className="grid justify-items-center lg:absolute lg:top-full lg:mt-2">
                <span className="mt-2 bg-[#040812] px-1.5 text-[12px] font-semibold whitespace-nowrap text-white lg:mt-0">Site gateway</span>
                <span className="bg-[#040812] px-1.5 text-[11px] text-white/50">Zone 2</span>
              </span>
            </div>
          </div>

          {/* Zone 3: the control plane. */}
          <div ref={engineCol} className="relative grid justify-items-center lg:pt-[26px]">
            <button
              ref={engine}
              type="button"
              {...hover("engine")}
              aria-label={ENGINE.label}
              className={cn(
                "relative grid size-[120px] place-items-center rounded-full border border-[#7cb0ff]/30 bg-[radial-gradient(circle,rgb(20_99_243/0.38),rgb(4_8_18/0.7)_70%)] backdrop-blur-sm outline-none focus-visible:ring-2 focus-visible:ring-[#7cb0ff] lg:size-[176px]",
                active === "engine" && "border-[#7cb0ff]/70",
              )}
            >
              <span className="absolute inset-[-18px] rounded-full border border-white/10 lg:inset-[-26px]" aria-hidden="true" />
              <img
                src="/favicon-192.png"
                alt=""
                className="size-14 rounded-2xl drop-shadow-[0_0_30px_rgb(20_99_243/0.7)] motion-safe:animate-[pulse_4s_ease-in-out_infinite] lg:size-20"
              />
            </button>
            <span className="grid justify-items-center lg:absolute lg:top-full lg:mt-6">
              <span className="mt-5 text-center text-[13px] font-semibold whitespace-nowrap text-white lg:mt-0 lg:text-sm">SensiOS control plane</span>
              <span className="text-center text-[11px] whitespace-nowrap text-white/50">Zone 3 · Cloud or your servers</span>
            </span>
            <button
              type="button"
              {...hover("trunk")}
              className="mt-2 rounded-full border border-white/12 px-2.5 py-1 text-[11px] text-white/65 hover:border-white/30 lg:hidden"
            >
              <span className="text-[#4ee08f]">↑ events</span> · <span className="text-[#7cb0ff]">↓ commands</span>
            </button>
          </div>

          {/* What the control plane serves. */}
          <div className="grid w-full gap-3">
            <span className="text-[11px] font-semibold tracking-[0.14em] text-white/50 uppercase lg:text-right">Serves</span>
            <div ref={outGroup} role="group" aria-label="What the control plane serves" className="flex flex-wrap gap-1.5 lg:grid lg:gap-2">
              {OUTPUTS.map((n) => nodeButton(n, "out"))}
            </div>
          </div>
        </div>
      </div>

      {/* Legend for the two lanes on the trunk (wide layout), and the selected node's explanation. */}
      <div className="hidden items-center justify-center gap-6 text-[12px] text-white/60 lg:flex">
        <button type="button" {...hover("trunk")} className="flex items-center gap-2 hover:text-white">
          <span className="h-0.5 w-6 rounded-full bg-[#4ee08f]" aria-hidden="true" /> Events and results, up
        </button>
        <button type="button" {...hover("trunk")} className="flex items-center gap-2 hover:text-white">
          <span className="h-0.5 w-6 rounded-full bg-[#7cb0ff]" aria-hidden="true" /> Approved commands, back in the reply
        </button>
      </div>
      <div
        id="arch-flow-detail"
        aria-live="polite"
        className="mx-auto grid min-h-[96px] w-full max-w-3xl content-start rounded-2xl border border-white/12 bg-[#060b18]/70 px-4 py-3 backdrop-blur-md"
      >
        {selected ? (
          <div key={selected.id} className="arch-fade">
            <p className="m-0 text-[14px] font-semibold text-white">{selected.label}</p>
            <p className="m-0 mt-0.5 text-[13.5px] leading-snug text-white/75">{selected.detail}</p>
          </div>
        ) : (
          <p className="m-0 self-center text-[13.5px] text-white/55">{HINT}</p>
        )}
      </div>
    </figure>
  );
}
