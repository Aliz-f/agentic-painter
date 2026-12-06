import { useEffect, useState } from "react";
import type { MouseEvent } from "react";
import { AppHeader } from "./components/AppHeader";
import { ExecutionInspector } from "./components/ExecutionInspector";
import { HistorySidebar } from "./components/HistorySidebar";
import { NewPaintingStudio } from "./components/NewPaintingStudio";
import { PaintingWorkspace } from "./components/PaintingWorkspace";
import { RoundComparison, ScoreInspector } from "./components/RoundComparison";
import { RunHistory } from "./components/RunHistory";
import { StateGallery } from "./components/StateGallery";
import { StudioInspector } from "./components/StudioInspector";
import { mockStateFixtures } from "./services/mockStateFixtures";
import { mockStudioService, mockHealth } from "./services/mockStudioService";
import type { WorkspaceFixture } from "./types/studio";

function RunWorkspace({ studio }: { studio: WorkspaceFixture }) {
  const { run, rounds } = studio;
  const [selectedRound, setSelectedRound] = useState(studio.selectedRound);
  const [followLatest, setFollowLatest] = useState(true);
  const [isComparing, setIsComparing] = useState(false);
  const selected = rounds.find(r => r.number === (followLatest ? studio.selectedRound : selectedRound));
  const comparable = rounds.filter(r => r.imageAvailable && r.status !== "error");
  const selectRound = (n: number) => { setSelectedRound(n); setFollowLatest(false); };
  if (!selected) return <section className="painting-workspace"><h2>{run.subject}</h2><p>{run.status} · {run.roundLabel}</p><p>No round detail fixture is available for this mock run.</p><a href="/runs">Back to history</a></section>;
  if (isComparing && comparable.length >= 2) return <>
    <RoundComparison run={run} rounds={comparable} selectedRound={selected.number} onReturn={() => setIsComparing(false)} onSelectRound={selectRound}/>
    <ScoreInspector rounds={rounds} selectedRound={selected.number} onSelectRound={selectRound}/>
  </>;
  return <>
    <PaintingWorkspace run={run} rounds={rounds} selectedRound={selected.number} followLatest={followLatest}
      onSelectRound={selectRound} onFollowLatest={() => setFollowLatest(true)} onCompareRounds={() => setIsComparing(true)}/>
    <ExecutionInspector events={[...studio.events].sort((a,b) => Number(a.id) - Number(b.id))} conversation={studio.conversation} metrics={studio.metrics}
      painterStage={studio.painterStage} criticStage={studio.criticStage} selectedRound={selected}/>
    <div className="mobile-artifact-actions" aria-label="Artifact actions">
      <button className="secondary-button" type="button" disabled>Download PNG (mock)</button>
      <button className="secondary-button" type="button" disabled>Export ZIP (mock)</button>
    </div>
  </>;
}

export default function MockApp() {
  const [path, setPath] = useState(() => window.location.pathname);
  useEffect(() => {
    const onPop = () => setPath(window.location.pathname);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const navigate = (next: string) => {
    if (next !== window.location.pathname) window.history.pushState({}, "", next);
    setPath(next);
  };
  const handleLink = (event: MouseEvent<HTMLDivElement>) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = (event.target as Element).closest("a[href]");
    if (!(link instanceof HTMLAnchorElement) || link.origin !== window.location.origin || link.target || link.hasAttribute("download") || link.search || link.hash) return;
    event.preventDefault(); navigate(link.pathname);
  };
  const routeId = path.match(/^\/runs\/([a-f0-9]{32})$/)?.[1];
  const studio = routeId ? mockStudioService.getWorkspace(routeId) : undefined;
  const isNew = path === "/", isHistory = path === "/runs";
  if (path === "/states") return <div onClick={handleLink}><StateGallery fixtures={mockStateFixtures}/></div>;
  return <div className="app-shell" onClick={handleLink}>
    <AppHeader health={mockHealth}/>
    <main className={`workspace-layout ${isHistory ? "history-layout" : ""}`}>
      <HistorySidebar runs={mockStudioService.getRecentRuns()} activeRunId={studio?.run.id} activeView={isNew ? "new" : isHistory ? "history" : "run"}/>
      {isNew ? <><NewPaintingStudio activeRun={mockStudioService.hasActiveRun()} onStartRun={async subject => { const run = await mockStudioService.startRun({subject}); navigate(`/runs/${run.id}`); }}/><StudioInspector activeRun={mockStudioService.hasActiveRun()}/></>
       : isHistory ? <RunHistory getRuns={mockStudioService.getRuns} onOpenRun={run => navigate(`/runs/${run.id}`)}/>
       : studio ? <RunWorkspace key={studio.run.id} studio={studio}/>
       : <section className="painting-workspace"><h2>Run not found</h2><p>This mock run does not exist in the current demo session.</p><a href="/runs">Back to history</a></section>}
    </main>
  </div>;
}
