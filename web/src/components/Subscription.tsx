import { useState } from "react";
import { ExternalLink, Loader2, RefreshCw, ShieldCheck } from "lucide-react";
import {
  AffectBadge,
  AffectButton,
  AffectCard,
  KeyValue,
  Notice,
  affectButtonClass,
  type BadgeTone,
} from "./affect/AffectPrimitives";
import { apiClient, type SubscriptionInfo } from "../lib/api";

const STATUS_TONE: Record<string, BadgeTone> = {
  active: "success",
  trialing: "success",
  past_due: "warning",
  unpaid: "warning",
  incomplete: "warning",
  paused: "warning",
  canceled: "danger",
  incomplete_expired: "danger",
  none: "neutral",
};

const STATUS_LABEL: Record<string, string> = {
  active: "Active",
  trialing: "Trial",
  past_due: "Payment overdue",
  unpaid: "Unpaid",
  incomplete: "Checkout not finished",
  paused: "Paused",
  canceled: "Canceled",
  incomplete_expired: "Checkout expired",
  none: "No subscription",
};

function formatDate(value: string | null | undefined): string | null {
  if (!value) return null;
  const asNumber = Number(value);
  const date = Number.isFinite(asNumber) && /^\d+$/.test(value) ? new Date(asNumber * 1000) : new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(undefined, { dateStyle: "medium" });
}

/** What the people in the organization can still do, in plain words. */
export function subscriptionMessage(info: SubscriptionInfo): { tone: BadgeTone; title: string; body: string } | null {
  if (info.deployment_mode !== "sensifai_hosted") return null;
  if (info.billing_state === "active") {
    if (info.subscription?.wallet_depleted) {
      return {
        tone: "warning",
        title: "Prepaid balance used up",
        body: "Top up your Sensifai wallet to keep prepaid add-ons running. Fleet operations are not affected.",
      };
    }
    return null;
  }
  if (info.billing_state === "grace") {
    return {
      tone: "warning",
      title: "Payment needs attention",
      body: "Everything keeps working while the billing owner updates the payment method on Sensifai.",
    };
  }
  if (info.reason === "stale") {
    return {
      tone: "danger",
      title: "Subscription could not be confirmed",
      body: "Sensifai has not been reachable for a while, so new changes are paused. Robots, E-Stop, cancel and reconcile keep working.",
    };
  }
  return {
    tone: "danger",
    title: info.has_subscription ? "Subscription inactive" : "No active subscription",
    body: "Choose a plan on the Sensifai Marketplace to create missions, robots and sites. You can still view everything, export data, and use E-Stop, cancel and reconcile.",
  };
}

export function SubscriptionBanner({ info }: { info: SubscriptionInfo | null | undefined }) {
  if (!info) return null;
  const msg = subscriptionMessage(info);
  if (!msg) return null;
  return (
    <Notice
      tone={msg.tone}
      role="status"
      title={msg.title}
      action={
        info.marketplace_url ? (
          <a href={info.marketplace_url} target="_blank" rel="noreferrer" className={affectButtonClass("secondary", "sm")}>
            {info.has_subscription ? "Manage on Sensifai" : "Choose a plan"}
            <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
          </a>
        ) : undefined
      }
    >
      {msg.body}
    </Notice>
  );
}

export function SubscriptionCard({
  orgId,
  info,
  canManage,
  onChanged,
}: {
  orgId: string;
  info: SubscriptionInfo;
  canManage: boolean;
  onChanged: () => Promise<void> | void;
}) {
  const [busy, setBusy] = useState(false);
  const sub = info.subscription;
  const status = sub?.status ?? "none";
  const planName = sub?.price_model?.name ?? sub?.plan_code ?? null;
  const hasPlan = Boolean(info.has_subscription && sub && status !== "none");

  const checkAgain = async () => {
    setBusy(true);
    try {
      await apiClient.getSubscription(orgId, true);
      await onChanged();
    } finally {
      setBusy(false);
    }
  };

  return (
    <AffectCard
      title="Subscription"
      subtitle="Billed through the Sensifai Marketplace. Plans cover the whole organization."
      action={
        canManage ? (
          <AffectButton size="sm" onClick={() => void checkAgain()} disabled={busy} aria-label="Check subscription again">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <RefreshCw className="h-4 w-4" aria-hidden="true" />}
            Check again
          </AffectButton>
        ) : undefined
      }
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-lg font-semibold">{hasPlan ? planName ?? "RobotOps plan" : "No plan yet"}</span>
        <AffectBadge tone={STATUS_TONE[status] ?? "neutral"} dot>
          {STATUS_LABEL[status] ?? status}
        </AffectBadge>
        {sub?.cancel_at_period_end && <AffectBadge tone="warning">Ends at period end</AffectBadge>}
      </div>

      {hasPlan && sub ? (
        <div className="mt-4">
          <KeyValue
            items={[
              ...(sub.trial_end ? [{ k: "Trial ends", v: formatDate(sub.trial_end) }] : []),
              ...(sub.current_period_end
                ? [{ k: sub.cancel_at_period_end ? "Access until" : "Renews", v: formatDate(sub.current_period_end) }]
                : []),
              { k: "Billing owner", v: <code className="font-mono text-xs">{sub.billing_owner}</code> },
              ...(sub.price_model?.model_type ? [{ k: "Pricing", v: sub.price_model.model_type.replace(/_/g, " ") }] : []),
              ...(sub.checked_at ? [{ k: "Last confirmed", v: new Date(sub.checked_at).toLocaleString() }] : []),
            ]}
          />
        </div>
      ) : (
        <p className="mt-3 text-sm text-muted">
          This organization has no active RobotOps subscription. The billing owner
          {sub ? (
            <>
              {" "}
              (<code className="font-mono text-xs">{sub.billing_owner}</code>)
            </>
          ) : null}{" "}
          can choose a plan on the Sensifai Marketplace; it applies here within seconds.
        </p>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-3">
        {info.marketplace_url && (
          <a href={info.marketplace_url} target="_blank" rel="noreferrer" className={affectButtonClass(hasPlan ? "secondary" : "primary", "md")}>
            {hasPlan ? "Manage subscription" : "Choose a plan"}
            <ExternalLink className="h-4 w-4" aria-hidden="true" />
          </a>
        )}
        <span className="inline-flex items-center gap-1.5 text-xs text-muted">
          <ShieldCheck className="h-3.5 w-3.5 text-ok" aria-hidden="true" />
          E-Stop, cancel and reconcile never depend on billing.
        </span>
      </div>
    </AffectCard>
  );
}
