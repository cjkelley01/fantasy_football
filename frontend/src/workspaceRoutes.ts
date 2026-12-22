const paths = {
  home: "/home",
  transactions: "/transactions",
  transactionOverview: "/transactions/overview",
  waivers: "/transactions/waivers",
  team: "/my-team/overview",
  opportunities: "/transactions/discover",
  priorAnalyses: "/transactions/prior-analyses",
  transactionEvidence: "/transactions/evidence",
  trades: "/transactions/evaluate",
  league: "/league/overview",
  playoffs: "/league/playoff-race",
  matchups: "/league/matchups",
  baselineEvidence: "/league/baseline-evidence",
  history: "/history/seasons",
  records: "/history/records",
  mockDraft: "/tools/mock-draft",
  settings: "/settings",
  simulation: "/tools/simulation",
} as const;

export type Destination = keyof typeof paths;
export const archiveViews = ["overview","standings","playoffs","results","my-season","replay"] as const;
export type ArchiveView = typeof archiveViews[number];
export const recordBookViews = ["overview","leaderboards","careers","championships","head-to-head","records"] as const;
export type RecordBookView = typeof recordBookViews[number];
export type WorkspaceRoute =
  | { destination: Exclude<Destination, "history" | "records" | "simulation" | "playoffs" | "baselineEvidence" | "matchups" | "transactionEvidence"> }
  | { destination: "playoffs"; commandCenter?: true }
  | { destination:"records"; view?:RecordBookView; year?:number }
  | { destination: "baselineEvidence"; runId?: string }
  | { destination: "transactionEvidence"; runId: string }
  | { destination: "simulation"; actionSearch?: true; monitor?: true; runId?: string }
  | { destination: "history"; year?: number; view?: ArchiveView; matchupId?: number }
  | { destination: "matchups"; myTeam?: true; view?: "schedule" | "rooting" };

export function readWorkspaceRoute(pathname: string): WorkspaceRoute {
  const path = pathname.replace(/\/$/, "");
  if (path === "/league/matchups/schedule") return {destination:"matchups",view:"schedule"};
  if (path === "/league/matchups/rooting") return {destination:"matchups",view:"rooting"};
  if (path === "/league/matchups/my-team") return {destination:"matchups",myTeam:true};
  if (path === "/tools/simulation/action-search") return {destination:"simulation",actionSearch:true};
  if (path === "/league/playoff-race/command-center") return {destination:"playoffs",commandCenter:true};
  const monitor=/^\/tools\/simulation\/monitor(?:\/([\w-]+))?$/.exec(path);
  if(monitor)return {destination:"simulation",monitor:true,runId:monitor[1]};
  if (path === "/players-moves/opportunities") return {destination:"opportunities"};
  if (path === "/players-moves/trade-lab") return {destination:"trades"};
  const forecast = /^\/league\/baseline-evidence\/([\w-]+)$/.exec(path);
  if (forecast) return { destination: "baselineEvidence", runId: forecast[1] };
  const evidence = /^\/transactions\/evidence\/([\w-]+)$/.exec(path);
  if (evidence) return {destination:"transactionEvidence",runId:evidence[1]};
  if (path === paths.transactionEvidence) return {destination:"priorAnalyses"};
  const archive = /^\/history\/seasons\/(\d{4})(?:\/(overview|standings|playoffs|results|my-season|replay)(?:\/(\d+))?)?$/.exec(path);
  if (archive && Number(archive[1]) >= 2000) {
    const view=archiveViews.find(value=>value===archive[2]);
    const matchupId=(view==="playoffs" || view==="results") && archive[3] ? Number(archive[3]) : undefined;
    return { destination: "history", year: Number(archive[1]), view, matchupId };
  }
  const records=/^\/history\/records\/([a-z-]+)(?:\/(\d{4}))?$/.exec(path);
  const recordView=recordBookViews.find(view=>view===records?.[1]);
  if(recordView)return {destination:"records",view:recordView,year:records?.[2]?Number(records[2]):undefined};
  const destination = (Object.keys(paths) as Destination[]).find(key => paths[key] === path);
  return { destination: destination === "transactionEvidence" ? "priorAnalyses" : destination ?? "home" };
}

export function workspacePath(route: WorkspaceRoute): string {
  if(route.destination==="records"){
    const view=route.view ?? "overview";
    return paths.records+(view!=="overview" || route.year!==undefined?"/"+view:"")+
      (route.year!==undefined?"/"+route.year:"");
  }
  if (route.destination === "transactionEvidence") return `${paths.transactionEvidence}/${encodeURIComponent(route.runId)}`;
  if (route.destination === "baselineEvidence" && route.runId) {
    return `${paths.baselineEvidence}/${encodeURIComponent(route.runId)}`;
  }
  if (route.destination === "matchups" && route.view) return `${paths.matchups}/${route.view}`;
  if (route.destination === "matchups" && route.myTeam) return `${paths.matchups}/my-team`;
  if (route.destination === "simulation" && route.actionSearch) return "/tools/simulation/action-search";
  if (route.destination === "simulation" && route.monitor)
    return paths.simulation+"/monitor"+(route.runId?"/"+encodeURIComponent(route.runId):"");
  if (route.destination === "playoffs" && route.commandCenter) return paths.playoffs+"/command-center";
  return route.destination === "history" && route.year !== undefined
    ? `${paths.history}/${route.year}${route.view && route.view!=="overview" ? "/"+route.view : ""}${route.matchupId!==undefined ? "/"+route.matchupId : ""}`
    : paths[route.destination];
}
