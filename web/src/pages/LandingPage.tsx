import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  ArrowDown,
  ArrowRight,
  Bot,
  Check,
  CircleSlash,
  Cloud,
  FileCheck2,
  Fingerprint,
  HeartPulse,
  Layers,
  Link2,
  Lock,
  MessageCircleQuestion,
  OctagonX,
  Pause,
  Play,
  Plug,
  Radar,
  RotateCcw,
  ScrollText,
  Server,
  ShieldCheck,
  SkipForward,
  Workflow,
} from "lucide-react";
import { ArchitectureFlow } from "../components/ArchitectureFlow";
import { ProductVideo } from "../components/ProductVideo";
import { MarketingFooter, MarketingHeader } from "../components/MarketingChrome";
import { BrandMark } from "../components/Brand";
import { Accordion } from "../components/ui/primitives";
import { cn } from "../lib/cn";
import type { Theme } from "../lib/theme";
import "../styles/landing.css";

/*
 * Public landing page, told in the order an operations lead meets the problem: the film (the floor
 * waking up), three pinned beats on why fleets are hard to run, the five steps over real console
 * screens, the architecture, the rules the control plane enforces, AI agents, editions, questions and
 * the way in. The film and stills are generated imagery; every product screen is a capture of the
 * running console (sandbox data).
 */

/* ------------------------------------------------------------------------------------- content */

const FILM = {
  mp4: "/media/landing/hero.mp4",
  webm: "/media/landing/hero.webm",
  first: "/media/landing/hero-first.webp",
  last: "/media/landing/hero-last.webp",
};

const FLOOR_BEATS = [
  {
    still: "/media/landing/beat-1.webp",
    kicker: "Mixed fleets",
    line: "Three vendors. Four ROS versions. One floor.",
    detail:
      "ROS 1 Noetic is end-of-life, ROS 2 has several active releases and AGVs speak VDA 5050. Each one usually brings its own tools, scripts and dashboards.",
  },
  {
    still: "/media/landing/beat-2.webp",
    kicker: "Unguarded commands",
    line: "A timed-out command is not a failed command.",
    detail:
      "Scripts and AI agents call robots directly. When a call times out it often gets retried, without anyone checking what the robot actually did.",
  },
  {
    still: "/media/landing/beat-3.webp",
    kicker: "No evidence",
    line: "The record should exist before anyone asks for it.",
    detail:
      "After an incident, few sites can show who approved what, which robot moved and what it really did. SensiOS RobotOps records all three as it happens.",
  },
];

const STEPS = [
  {
    n: "01",
    icon: Plug,
    title: "Connect without opening a port.",
    text: "Install an adapter next to each robot: ROS 2, ROS 1 Noetic in its own container, or a VDA 5050 / Open-RMF bridge. The site gateway only dials out, over mutual TLS.",
    screen: "overview",
    alt: "Console overview: fleet health, open missions and approvals for one workspace.",
  },
  {
    n: "02",
    icon: Radar,
    title: "Available means proven healthy.",
    text: "Each robot reports its capabilities in one model. A capability is marked available only after a short-deadline health check passes and telemetry is fresh. Seeing a ROS topic is not enough.",
    screen: "robots",
    alt: "Robots page: each robot with its middleware, health and capabilities.",
  },
  {
    n: "03",
    icon: ShieldCheck,
    title: "People approve the exact command.",
    text: "Roles, workspaces and policies decide who may do what, and where. Risky actions wait for a person, who approves a digest of the exact payload. Change one parameter and the approval is void.",
    screen: "approvals",
    alt: "Approvals page: a pending mission with its risk class and payload digest.",
  },
  {
    n: "04",
    icon: Workflow,
    title: "Missions that cannot fight over a robot.",
    text: "Every mission follows a strict 16-state lifecycle with leases and fencing tokens. If a connection drops mid-step, the mission stops at “outcome unknown” until a person checks the floor.",
    screen: "missions",
    alt: "Missions page: missions with their lifecycle state and robot.",
  },
  {
    n: "05",
    icon: FileCheck2,
    title: "Proof you can check in one click.",
    text: "Every decision lands in a hash-chained audit log and every run is recorded as MCAP telemetry. Verify the whole chain for an organization with one click.",
    screen: "audit",
    alt: "Audit log: hash-chained policy decisions with a verify button.",
  },
];

const RULES = [
  {
    icon: Fingerprint,
    title: "Approvals bound to the payload",
    text: "A reviewer approves a SHA-256 digest of the exact command. Each approval can be used once.",
  },
  {
    icon: CircleSlash,
    title: "No blind retries",
    text: "A step with an unknown outcome locks the mission until a person records what really happened.",
  },
  {
    icon: OctagonX,
    title: "E-stop is never throttled",
    text: "Emergency stop, cancel and reconcile bypass quotas, billing state and rate limits.",
  },
  {
    icon: HeartPulse,
    title: "Health you can trust",
    text: "Stale or unhealthy robots are blocked from motion until a health check passes again.",
  },
  {
    icon: Layers,
    title: "Simulation stays simulation",
    text: "Simulation, staging and production are separate workspaces, colour-coded on every screen.",
  },
  {
    icon: ScrollText,
    title: "Tamper-evident audit",
    text: "Each policy decision is chained to the previous one per organization, and checkable at any time.",
  },
];

const STACKS = [
  "ROS 2 Lyrical",
  "ROS 2 Jazzy",
  "ROS 2 Humble (compat)",
  "ROS 1 Noetic (isolated)",
  "VDA 5050 v3.0.0",
  "ISO 21423:2026",
  "Open-RMF",
  "MCAP",
  "Gazebo",
  "MCP 2026-07-28",
  "OIDC (Keycloak, Sensifai Logto)",
  "PostgreSQL 17",
];

const EDITIONS = [
  {
    name: "Community",
    tag: "Apache-2.0 · self-hosted",
    icon: Server,
    text: "Free to run on your own servers. No feature that affects safety is held back.",
    items: [
      "Control plane, edge gateway, adapters and console",
      "Missions, approvals, reconciliation, E-stop",
      "Hash-chained audit, MCAP telemetry, simulation",
      "Governed MCP server for AI agents",
      "1 organization · 3 workspaces · 25 robots · 25 users",
    ],
    cta: { label: "Run it yourself", href: "#quickstart" },
    featured: false,
  },
  {
    name: "Enterprise · self-hosted",
    tag: "Commercial licence",
    icon: Lock,
    text: "For regulated and air-gapped sites. Licensed with an offline signed file; no call home.",
    items: [
      "Everything in Community, without the soft limits",
      "Mandatory 4-eyes approval (approver ≠ requester)",
      "SCIM 2.0 directory sync and IdP role mapping",
      "Offline Ed25519 licences for air-gapped sites",
      "Backup, restore, support bundles, Helm chart",
    ],
    cta: { label: "Talk to Sensifai", href: "https://sensifai.com" },
    featured: false,
  },
  {
    name: "Enterprise · hosted by Sensifai",
    tag: "Sensifai Marketplace subscription",
    icon: Cloud,
    text: "We run the control plane; you connect your sites. Sign in with your Sensifai account.",
    items: [
      "Everything in Enterprise, operated by Sensifai",
      "Sign in with Sensifai; each account gets its own organization",
      "Subscription managed on the Sensifai Marketplace",
      "Your robots stay on your network behind the gateway",
      "Safety actions never depend on the subscription",
    ],
    cta: { label: "Sign in with Sensifai", href: "/app/overview" },
    featured: true,
  },
];

const FAQ: { q: string; a: ReactNode }[] = [
  {
    q: "Does SensiOS RobotOps replace our safety controllers?",
    a: "No. It is an operations and governance layer. Certified safety controllers, safety PLCs and hard real-time motion control stay exactly where they are. RobotOps decides who may send which mission, records it, and never gets in the way of an emergency stop.",
  },
  {
    q: "Do we need to open a port in the factory firewall?",
    a: "No. The site gateway only makes outbound connections to the control plane, over mutual TLS. Robots stay on the local network and talk only to their adapter.",
  },
  {
    q: "Which robots can we connect today?",
    a: "ROS 2 (Lyrical, Jazzy, Humble for compatibility), ROS 1 Noetic in an isolated container, and VDA 5050 or Open-RMF fleets through bridges. Interoperability standards are used for integration, not as functional-safety mechanisms.",
  },
  {
    q: "Can an AI agent move a robot?",
    a: "Only inside the limits you set: workspace, site, capability and maximum risk class, on behalf of a named user. Agents are read-only by default, can never approve, and can be revoked instantly.",
  },
  {
    q: "What happens if our subscription lapses?",
    a: "The organization becomes read-only for new work: no new missions, robots or members. Running missions finish or park, and emergency stop, cancel and reconcile always keep working.",
  },
  {
    q: "Can we run it fully offline?",
    a: "Yes. Community and self-hosted Enterprise run without internet access. Enterprise is licensed with an offline signed file bound to your installation.",
  },
];

/* --------------------------------------------------------------------------------------- hooks */

function useMedia(query: string) {
  const [match, setMatch] = useState(() =>
    typeof window !== "undefined" ? window.matchMedia(query).matches : false,
  );
  useEffect(() => {
    const q = window.matchMedia(query);
    const on = () => setMatch(q.matches);
    on();
    q.addEventListener("change", on);
    return () => q.removeEventListener("change", on);
  }, [query]);
  return match;
}

/** Progress of a tall pinned section (0..1) written as --p; returns the current beat index. */
function useChapters<T extends HTMLElement>(count: number) {
  const ref = useRef<T>(null);
  const [index, setIndex] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let raf = 0;
    const update = () => {
      raf = 0;
      const r = el.getBoundingClientRect();
      const p = Math.min(1, Math.max(0, -r.top / Math.max(1, r.height - window.innerHeight)));
      el.style.setProperty("--p", p.toFixed(4));
      setIndex(Math.min(count - 1, Math.floor(p * count)));
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [count]);
  return [ref, index] as const;
}

/** The step whose text crosses the middle of the viewport. */
function useActiveStep(count: number) {
  const [active, setActive] = useState(0);
  useEffect(() => {
    const els = Array.from({ length: count }, (_, i) => document.getElementById(`how-step-${i}`)).filter(
      (el): el is HTMLElement => Boolean(el),
    );
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) setActive(els.indexOf(e.target as HTMLElement));
      },
      { rootMargin: "-45% 0px -45% 0px" },
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [count]);
  return active;
}

function Reveal({ children, className }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([e]) => {
        if (e?.isIntersecting) {
          setShown(true);
          io.disconnect();
        }
      },
      { rootMargin: "0px 0px -10% 0px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return (
    <div ref={ref} className={cn("lp-reveal", className)} data-shown={shown}>
      {children}
    </div>
  );
}

/* --------------------------------------------------------------------------------------- parts */

function SectionHead({
  id,
  eyebrow,
  title,
  lead,
  icon,
  dark = false,
  center = false,
}: {
  id: string;
  eyebrow: string;
  title: ReactNode;
  lead?: ReactNode;
  icon?: ReactNode;
  dark?: boolean;
  center?: boolean;
}) {
  return (
    <Reveal className={cn("grid max-w-3xl gap-4", center && "mx-auto justify-items-center text-center")}>
      <span className={cn("lp-eyebrow", dark && "lp-eyebrow-dark")}>
        {icon}
        {eyebrow}
      </span>
      <h2 id={id} className={cn("lp-title", dark && "!text-white")}>
        {title}
      </h2>
      {lead ? <p className={cn("lp-lead", dark && "!text-white/70")}>{lead}</p> : null}
    </Reveal>
  );
}

function Screen({ name, alt, className, eager = false }: { name: string; alt: string; className?: string; eager?: boolean }) {
  return (
    <figure className={cn("lp-frame m-0", className)}>
      <div className="lp-frame-bar" aria-hidden="true">
        <i />
        <i />
        <i />
        <span>sensios.sensifai.com</span>
      </div>
      <img
        src={`/landing/screens/${name}.webp`}
        alt={alt}
        width={1440}
        height={900}
        loading="eager"
        fetchPriority={eager ? "high" : "low"}
        className="block h-auto w-full"
      />
    </figure>
  );
}

/* ---------------------------------------------------------------------------------------- hero */

function Hero({ theme, onToggleTheme }: { theme: Theme; onToggleTheme: () => void }) {
  const reduced = useMedia("(prefers-reduced-motion: reduce)");
  const video = useRef<HTMLVideoElement>(null);
  const section = useRef<HTMLElement>(null);
  const [ended, setEnded] = useState(false);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (reduced) setEnded(true);
  }, [reduced]);

  // Scrolling never drives the film; it only adds a little depth as the hero leaves.
  useEffect(() => {
    if (reduced) return;
    const el = section.current;
    if (!el) return;
    let raf = 0;
    const update = () => {
      raf = 0;
      const leave = Math.min(1, Math.max(0, -el.getBoundingClientRect().top / el.offsetHeight));
      el.style.setProperty("--leave", leave.toFixed(4));
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(update);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    update();
    return () => {
      window.removeEventListener("scroll", onScroll);
      cancelAnimationFrame(raf);
    };
  }, [reduced]);

  const toggle = () => {
    const v = video.current;
    if (!v) return;
    if (v.paused) {
      void v.play();
      setPaused(false);
    } else {
      v.pause();
      setPaused(true);
    }
  };
  const skip = () => {
    const v = video.current;
    if (v) {
      v.pause();
      if (Number.isFinite(v.duration)) v.currentTime = v.duration;
    }
    setEnded(true);
  };
  const replay = () => {
    const v = video.current;
    setEnded(false);
    setPaused(false);
    if (v) {
      v.currentTime = 0;
      void v.play();
    }
  };

  return (
    <section
      ref={section}
      className="lp-hero relative h-[100svh] min-h-[600px] overflow-hidden bg-[#040812] text-white"
      aria-label="SensiOS RobotOps: every robot, one set of rules"
    >
      <div className="lp-hero-media absolute inset-0">
        {reduced ? (
          <img src={FILM.last} alt="" className="size-full object-cover" />
        ) : (
          <video
            ref={video}
            className="size-full object-cover"
            poster={FILM.first}
            autoPlay
            muted
            playsInline
            preload="auto"
            aria-hidden="true"
            onEnded={() => setEnded(true)}
            onPlay={() => setPaused(false)}
          >
            <source src={FILM.webm} type="video/webm" />
            <source src={FILM.mp4} type="video/mp4" />
          </video>
        )}
      </div>
      <div className="lp-hero-shade pointer-events-none absolute inset-0" data-visible={ended} />

      <MarketingHeader theme={theme} onToggleTheme={onToggleTheme} floating />

      <div className="lp-hero-end absolute inset-x-0 bottom-0 z-10 pb-24 sm:pb-20" data-visible={ended} aria-hidden={!ended}>
        <div className="lp-wrap grid justify-items-center gap-4 text-center">
          <p className="lp-eyebrow lp-eyebrow-dark">SensiOS RobotOps · release candidate 1.0</p>
          <h1 className="max-w-[18ch] text-balance text-[38px] leading-[1.02] font-semibold tracking-[-0.04em] text-white sm:text-[58px] lg:text-[72px]">
            Every robot. One set of rules.
          </h1>
          <p className="max-w-[60ch] text-[15px] leading-relaxed text-white/75 sm:text-[17px]">
            Connect ROS 2, ROS 1 and VDA 5050 robots to one control plane. Every mission is checked,
            approved by a person when it matters, and recorded as evidence you can verify.
          </p>
          <div className="flex flex-wrap justify-center gap-2.5 pt-2">
            <Link to="/app/overview" className="lp-btn lp-btn-primary" tabIndex={ended ? 0 : -1}>
              Open the console <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <a href="#how" className="lp-btn lp-btn-ghost" tabIndex={ended ? 0 : -1}>
              See it step by step <ArrowDown className="h-4 w-4" aria-hidden="true" />
            </a>
          </div>
        </div>
      </div>

      {/* The message is always in the document for readers who never see the film end. */}
      {!ended ? <h1 className="sr-only">SensiOS RobotOps: every robot, one set of rules.</h1> : null}

      {!reduced ? (
        <div className="absolute right-4 bottom-4 z-20 flex items-center gap-2 sm:right-8 sm:bottom-6">
          {ended ? (
            <button type="button" onClick={replay} className="lp-hero-ctl">
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Replay
            </button>
          ) : (
            <>
              <button
                type="button"
                onClick={toggle}
                className="lp-hero-ctl"
                aria-label={paused ? "Play the film" : "Pause the film"}
              >
                {paused ? <Play className="h-3.5 w-3.5" aria-hidden="true" /> : <Pause className="h-3.5 w-3.5" aria-hidden="true" />}
              </button>
              <button type="button" onClick={skip} className="lp-hero-ctl">
                <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
                Skip intro
              </button>
            </>
          )}
        </div>
      ) : null}
    </section>
  );
}

/* ----------------------------------------------------------------------------------- the floor */

function TheFloor() {
  const [ref, beat] = useChapters<HTMLElement>(FLOOR_BEATS.length);
  return (
    <section id="floor" ref={ref} className="lp-pin relative h-[300svh] bg-[#040812] text-white" aria-labelledby="floor-title">
      <h2 id="floor-title" className="sr-only">
        Why it exists: robot fleets grew faster than the tools to run them
      </h2>
      <div className="sticky top-0 h-svh overflow-hidden">
        {FLOOR_BEATS.map((b, i) => (
          <img
            key={b.still}
            src={b.still}
            alt=""
            decoding="async"
            loading={i === 0 ? "eager" : "lazy"}
            className={cn(
              "lp-pin-zoom absolute inset-0 size-full object-cover transition-opacity duration-[1200ms]",
              i === beat ? "opacity-100" : "opacity-0",
            )}
          />
        ))}
        <div
          className="absolute inset-0 bg-[linear-gradient(to_top,rgb(4_8_18/0.96),rgb(4_8_18/0.45)_55%,rgb(4_8_18/0.55))]"
          aria-hidden="true"
        />
        <div className="lp-wrap relative grid h-full content-end gap-8 pt-24 pb-[12svh]">
          <div className="relative min-h-[16rem]">
            {FLOOR_BEATS.map((b, i) => (
              <div
                key={b.kicker}
                className="lp-beat absolute inset-x-0 bottom-0 grid max-w-4xl gap-4"
                data-active={i === beat}
                aria-hidden={i !== beat}
              >
                <span className="lp-eyebrow lp-eyebrow-dark">
                  {String(i + 1).padStart(2, "0")} · {b.kicker}
                </span>
                <span className="text-[32px] leading-[1.04] font-semibold tracking-[-0.035em] text-balance sm:text-[52px] lg:text-[64px]">
                  {b.line}
                </span>
                <span className="max-w-[58ch] text-[15px] leading-relaxed text-white/70 sm:text-[17px]">{b.detail}</span>
              </div>
            ))}
            <p className="sr-only">{FLOOR_BEATS.map((b) => `${b.kicker}: ${b.line} ${b.detail}`).join(" ")}</p>
          </div>
          <div className="flex items-center gap-2" aria-hidden="true">
            {FLOOR_BEATS.map((b, i) => (
              <span
                key={b.kicker}
                className={cn("h-0.5 rounded-full transition-all duration-500", i === beat ? "w-10 bg-[#7cb0ff]" : "w-5 bg-white/30")}
              />
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

/* -------------------------------------------------------------------------------- how it works */

function HowItWorks() {
  const active = useActiveStep(STEPS.length);
  return (
    <section id="how" className="lp-section scroll-mt-4 bg-bg" aria-labelledby="how-title">
      <div className="lp-wrap grid grid-cols-[minmax(0,1fr)] gap-12">
        <SectionHead
          id="how-title"
          eyebrow="How it works"
          title="From plugged in to trusted in production."
          lead="Five steps, each enforced by the control plane rather than by convention. These are real screens of the console, captured from the sandbox workspace."
        />
        <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[0.8fr_1.2fr] lg:gap-16">
          <ol className="grid gap-14 lg:gap-0">
            {STEPS.map((s, i) => {
              const Icon = s.icon;
              const on = i === active;
              return (
                <li key={s.n} id={`how-step-${i}`} className="grid content-center gap-4 lg:min-h-[72svh]">
                  <span className="flex items-center gap-3">
                    <span
                      className={cn(
                        "lp-step-icon grid size-11 place-items-center rounded-xl transition-opacity duration-500",
                        !on && "lg:opacity-40",
                      )}
                    >
                      <Icon className="size-5" aria-hidden="true" />
                    </span>
                    <span className="font-mono text-[13px] text-muted">
                      {s.n} / {String(STEPS.length).padStart(2, "0")}
                    </span>
                  </span>
                  <h3
                    className={cn(
                      "text-[28px] leading-[1.08] font-semibold tracking-[-0.03em] text-ink transition-colors duration-500 sm:text-[34px]",
                      !on && "lg:text-muted",
                    )}
                  >
                    {s.title}
                  </h3>
                  <p className="max-w-[46ch] text-[16px] leading-relaxed text-muted">{s.text}</p>
                  <Screen name={s.screen} alt={s.alt} className="lg:hidden" />
                </li>
              );
            })}
          </ol>
          <div className="hidden lg:block">
            <div className="sticky top-[14svh]">
              <div className="relative aspect-[1440/930]">
                {STEPS.map((s, i) => (
                  <Screen
                    key={s.screen}
                    name={s.screen}
                    alt={i === active ? s.alt : ""}
                    eager={i === 0}
                    className={cn(
                      "absolute inset-0 transition-all duration-700",
                      i === active ? "translate-y-0 opacity-100" : "pointer-events-none translate-y-3 opacity-0",
                    )}
                  />
                ))}
              </div>
            </div>
          </div>
        </div>
        <Link to="/docs" className="inline-flex items-center gap-1.5 justify-self-start text-[15px] font-semibold text-accent hover:underline">
          Read the full guide <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      </div>
    </section>
  );
}

/* -------------------------------------------------------------------------------- architecture */

function Architecture() {
  return (
    <section id="architecture" className="relative overflow-hidden bg-[#040812] text-white lp-section" aria-labelledby="arch-title">
      <div className="lp-grid-bg absolute inset-0" aria-hidden="true" />
      <div className="lp-wrap relative grid grid-cols-[minmax(0,1fr)] gap-12">
        <SectionHead
          id="arch-title"
          eyebrow="Architecture"
          dark
          title="Three zones. One direction of trust."
          lead="Robots stay on the local network. The site gateway only ever dials out, so no inbound port opens in the factory firewall. The control plane runs on your servers or is hosted by Sensifai."
        />
        <Reveal>
          <ArchitectureFlow />
        </Reveal>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------- safety */

function Rules() {
  return (
    <section id="safety" className="lp-section scroll-mt-4 bg-surface" aria-labelledby="safety-title">
      <div className="lp-wrap grid grid-cols-[minmax(0,1fr)] gap-12">
        <SectionHead
          id="safety-title"
          eyebrow="Safety model"
          title="The safe action is always the easy one."
          lead="These rules live in the control plane itself, not only in the user interface, so every client gets them: the console, scripts and AI agents alike."
        />
        <ol className="grid gap-px overflow-hidden rounded-[22px] border border-line bg-line sm:grid-cols-2 lg:grid-cols-3">
          {RULES.map((r, i) => {
            const Icon = r.icon;
            return (
              <li key={r.title} className="grid content-start gap-3 bg-surface p-7">
                <span className="flex items-center justify-between">
                  <span className="lp-step-icon grid size-10 place-items-center rounded-xl">
                    <Icon className="size-[18px]" aria-hidden="true" />
                  </span>
                  <span className="font-mono text-[12px] text-muted">{String(i + 1).padStart(2, "0")}</span>
                </span>
                <h3 className="text-[18px] font-semibold tracking-[-0.01em] text-ink">{r.title}</h3>
                <p className="text-[15px] leading-relaxed text-muted">{r.text}</p>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}

/* -------------------------------------------------------------------------------------- agents */

function Agents() {
  const points = [
    { icon: Bot, t: "Read-only by default", d: "Agents observe topics and status without motion rights." },
    { icon: Lock, t: "A risk ceiling per agent", d: "Anything above the agent’s maximum risk class is refused." },
    { icon: Fingerprint, t: "Agents never approve", d: "Agents can propose; approval is for people only." },
    { icon: Link2, t: "Streamable HTTP and STDIO", d: "OAuth-protected HTTP for remote clients, STDIO for local ones." },
  ];
  return (
    <section id="agents" className="lp-section bg-bg" aria-labelledby="agents-title">
      <div className="lp-wrap grid grid-cols-[minmax(0,1fr)] items-center gap-12 lg:grid-cols-[0.9fr_1.1fr] lg:gap-16">
        <div className="grid gap-8">
          <SectionHead
            id="agents-title"
            eyebrow="AI agents"
            title="Let AI plan. Keep people in charge of motion."
            lead="Your fleet is exposed through a governed Model Context Protocol server. Each agent acts for a named user, inside the workspaces, sites and capabilities you allow, and can be revoked instantly."
          />
          <ul className="grid gap-5 sm:grid-cols-2">
            {points.map((p) => (
              <li key={p.t} className="grid gap-1.5">
                <span className="flex items-center gap-2 text-[15px] font-semibold text-ink">
                  <p.icon className="h-4 w-4 text-accent" aria-hidden="true" />
                  {p.t}
                </span>
                <span className="text-[14px] leading-relaxed text-muted">{p.d}</span>
              </li>
            ))}
          </ul>
        </div>
        <Reveal>
          <Screen name="agents" alt="AI agents page: agents with their risk ceiling, scopes and a revoke button." />
        </Reveal>
      </div>
    </section>
  );
}

/* -------------------------------------------------------------------------------- works with */

function WorksWith() {
  return (
    <section className="border-y border-line bg-surface py-16" aria-labelledby="stack-title">
      <div className="lp-wrap grid justify-items-center gap-7 text-center">
        <span className="lp-eyebrow">Works with</span>
        <h2 id="stack-title" className="text-[24px] font-semibold tracking-[-0.02em] text-ink sm:text-[28px]">
          The robotics stack you already run.
        </h2>
        <ul className="flex max-w-4xl flex-wrap justify-center gap-2">
          {STACKS.map((s) => (
            <li key={s} className="rounded-full border border-line bg-bg px-3.5 py-1.5 text-[14px] font-medium text-ink">
              {s}
            </li>
          ))}
        </ul>
        <p className="max-w-2xl text-[13px] text-muted">
          VDA 5050, ISO 21423 and Open-RMF are supported for interoperability. They are not used as, and do not
          replace, functional-safety mechanisms.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------------------------ editions */

function Editions() {
  return (
    <section id="editions" className="lp-section scroll-mt-4 bg-bg" aria-labelledby="editions-title">
      <div className="lp-wrap grid grid-cols-[minmax(0,1fr)] gap-12">
        <SectionHead
          id="editions-title"
          eyebrow="Editions"
          center
          title="Open at the core. Enterprise where you need it."
          lead="Community is useful on its own. Enterprise adds the controls large and regulated sites ask for, on your servers or hosted by Sensifai."
        />
        <div className="grid gap-5 lg:grid-cols-3">
          {EDITIONS.map((e) => {
            const Icon = e.icon;
            const external = e.cta.href.startsWith("http");
            const internal = e.cta.href.startsWith("/");
            const ctaClass = cn("lp-btn mt-2 justify-center", e.featured ? "lp-btn-primary" : "lp-btn-outline");
            return (
              <div
                key={e.name}
                className={cn(
                  "flex flex-col gap-5 rounded-[22px] border p-7",
                  e.featured ? "border-accent bg-surface shadow-[var(--aui-shadow-lg)]" : "border-line bg-surface",
                )}
              >
                <div className="grid gap-2">
                  <span className="flex items-center gap-2 text-[13px] font-semibold text-muted">
                    <Icon className="h-4 w-4 text-accent" aria-hidden="true" />
                    {e.tag}
                  </span>
                  <h3 className="text-[22px] font-semibold tracking-[-0.02em] text-ink">{e.name}</h3>
                  <p className="text-[14px] leading-relaxed text-muted">{e.text}</p>
                </div>
                <ul className="grid flex-1 content-start gap-2.5 text-[14px] text-ink">
                  {e.items.map((it) => (
                    <li key={it} className="flex gap-2">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
                      {it}
                    </li>
                  ))}
                </ul>
                {internal ? (
                  <Link to={e.cta.href} className={ctaClass}>
                    {e.cta.label}
                  </Link>
                ) : (
                  <a href={e.cta.href} className={ctaClass} {...(external ? { rel: "noreferrer" } : {})}>
                    {e.cta.label}
                  </a>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------------------------- quickstart */

function Quickstart() {
  return (
    <section id="quickstart" className="lp-section scroll-mt-4 border-t border-line bg-surface" aria-labelledby="qs-title">
      <div className="lp-wrap grid grid-cols-[minmax(0,1fr)] items-center gap-12 lg:grid-cols-2">
        <SectionHead
          id="qs-title"
          eyebrow="Quickstart"
          title="Running on your machine in a few minutes."
          lead="The Community stack starts the control plane, PostgreSQL 17, object storage, Keycloak and this console with one Docker Compose command."
        />
        <Reveal>
          <div className="overflow-hidden rounded-[16px] border border-white/10 bg-[#060b18] shadow-[var(--aui-shadow-lg)]">
            <div className="flex items-center gap-1.5 border-b border-white/10 px-4 py-2.5" aria-hidden="true">
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
              <span className="ml-2 text-xs text-white/40">terminal</span>
            </div>
            <pre
              tabIndex={0}
              aria-label="Quickstart commands"
              className="overflow-x-auto p-5 font-mono text-[13px] leading-relaxed text-white/85"
            >
              {`cp deploy/community/.env.example deploy/community/.env
# set real passwords in .env, then:
docker compose --env-file deploy/community/.env \\
  -f deploy/community/compose.yaml up -d --build

# Console   http://127.0.0.1:8080
# API       http://127.0.0.1:8000/readyz`}
            </pre>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

/* ----------------------------------------------------------------------------------------- faq */

function Faq() {
  return (
    <section id="faq" className="lp-section scroll-mt-4 bg-bg" aria-labelledby="faq-title">
      <div className="lp-wrap grid grid-cols-[minmax(0,1fr)] items-start gap-10 lg:grid-cols-[0.7fr_1.3fr]">
        <SectionHead
          id="faq-title"
          eyebrow="FAQ"
          icon={<MessageCircleQuestion className="size-3.5" aria-hidden="true" />}
          title="Questions, answered plainly."
        />
        <Accordion items={FAQ} className="rounded-[22px] border border-line bg-surface px-5 sm:px-7" />
      </div>
    </section>
  );
}

/* ----------------------------------------------------------------------------------------- cta */

function FinalCta() {
  return (
    <section className="relative overflow-hidden bg-[#040812] py-32 text-center text-white sm:py-44" aria-labelledby="cta-title">
      <img src="/media/landing/cta.webp" alt="" loading="lazy" decoding="async" className="absolute inset-0 size-full object-cover opacity-70" />
      <div
        className="absolute inset-0 bg-[linear-gradient(to_bottom,rgb(4_8_18/0.9),rgb(4_8_18/0.45)_55%,rgb(4_8_18/0.88))]"
        aria-hidden="true"
      />
      <div className="lp-wrap relative grid justify-items-center gap-6">
        <BrandMark className="h-11 w-11" />
        <h2 id="cta-title" className="max-w-[17ch] text-[40px] leading-[1.04] font-semibold tracking-[-0.035em] text-balance text-white sm:text-[64px]">
          See it with your own robots.
        </h2>
        <p className="max-w-xl text-[17px] text-white/70">
          Start in a simulation workspace. Nothing physical moves until you create a production workspace and
          connect a gateway.
        </p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <Link to="/app/overview" className="lp-btn lp-btn-primary">
            Open the console <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
          <Link to="/docs" className="lp-btn lp-btn-ghost">
            Read the guide
          </Link>
        </div>
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------------------------------- video */

function Watch() {
  return (
    <section id="watch" className="lp-section scroll-mt-4 bg-bg" aria-labelledby="watch-title">
      <div className="lp-wrap grid grid-cols-[minmax(0,1fr)] gap-10">
        <SectionHead
          id="watch-title"
          eyebrow="In 45 seconds"
          title="See it in the real console."
          lead={
            <>
              A short tour of the product, narrated. For the full walkthrough, chapter by chapter, see{" "}
              <Link to="/docs" className="text-accent underline-offset-4 hover:underline">
                How it works
              </Link>
              .
            </>
          }
        />
        <Reveal>
          <ProductVideo name="sensios-overview" title="SensiOS RobotOps in 45 seconds" className="mx-auto w-full max-w-5xl" />
        </Reveal>
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------------------------------- page */

export function LandingPage({ theme, onToggleTheme }: { theme: Theme; onToggleTheme: () => void }) {
  return (
    <div className="min-h-screen bg-bg text-ink">
      <a
        href="#how"
        className="sr-only z-50 rounded-md bg-surface px-3 py-2 text-ink focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip the intro
      </a>
      <Hero theme={theme} onToggleTheme={onToggleTheme} />
      <main id="main-content">
        <TheFloor />
        <Watch />
        <HowItWorks />
        <Architecture />
        <Rules />
        <Agents />
        <WorksWith />
        <Editions />
        <Quickstart />
        <Faq />
        <FinalCta />
      </main>
      <MarketingFooter />
    </div>
  );
}
