import { useState } from "react";
import { UserRound } from "lucide-react";

const injuryLabels: Record<string, readonly [string, string]> = {
  QUESTIONABLE: ["Q", "Questionable"], DOUBTFUL: ["D", "Doubtful"], OUT: ["O", "Out"],
  IR: ["IR", "Injured reserve"], DAY_TO_DAY: ["DTD", "Day to day"],
};

export function injuryTone(status: string | null) {
  if (status === "OUT" || status === "IR") return "out";
  if (status && injuryLabels[status]) return "watch";
}

export function InjuryBadge({ status }: { status: string | null }) {
  if (status === "ACTIVE") return null;
  const [code, label] = status && injuryLabels[status] || ["?", "Injury status unavailable"];
  return <span className="team-injury-badge" data-tone={injuryTone(status)} title={label}
    role="img" aria-label={label}>{code}</span>;
}

export function PlayerIdentity({ name, position, nflTeam, injuryStatus, imageUrl, onOpen }: {
  name: string; position?: string; nflTeam?: string | null; injuryStatus: string | null;
  imageUrl?: string; onOpen?: () => void;
}) {
  const [failedImage, setFailedImage] = useState<string>();
  return <span className="player-identity">
    <span className="player-avatar" aria-hidden="true">
      {imageUrl && failedImage !== imageUrl
        ? <img src={imageUrl} alt="" onError={() => setFailedImage(imageUrl)}/>
        : <UserRound size={16}/>}
    </span>
    <span className="player-identity-copy">
      <span>{onOpen ? <button type="button" onClick={onOpen}>{name}</button> : name} <InjuryBadge status={injuryStatus}/></span>
      <small>{[nflTeam, position].filter(Boolean).join(" / ") || "Player details unavailable"}</small>
    </span>
  </span>;
}
