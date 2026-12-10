import { useState } from "react";

type ScoreRow = {
  period: number; weeks: readonly number[]; opponent: string; outcome: "W" | "L" | "T";
  points: number; against: number;
};

const modes = ["Weekly scores", "Scoring margin", "Scoring trend"] as const;
const signed = (value: number) => `${value > 0 ? "+" : ""}${value.toFixed(1)}`;
export const weekLabel = (weeks: readonly number[]) => `W${weeks.join("/")}`;

export function MatchupScoreChart({ scores, average, openMatchup }: {
  scores: readonly ScoreRow[]; average?: number; openMatchup?: (period: number) => void;
}) {
  const [mode, setMode] = useState<typeof modes[number]>(modes[0]);
  const [selectedPeriod, setSelectedPeriod] = useState<number>();
  const selected = scores.find(row => row.period === selectedPeriod) ?? scores[scores.length - 1];
  const margin = mode === "Scoring margin";
  const trend = mode === "Scoring trend";
  const values = scores.flatMap(row => margin ? [row.points-row.against] : trend ? [row.points] : [row.points,row.against]);
  if (trend && average !== undefined) values.push(average);
  const min = Math.min(0,...values);
  const max = Math.max(1,...values);
  const unit = Math.pow(10, Math.floor(Math.log10((max-min)/4)));
  const step = [1,2,5,10].map(value=>value*unit).find(value=>(max-min)/value<=4) ?? 10*unit;
  const bottom = Math.floor(min/step)*step;
  const top = Math.ceil(max/step)*step;
  const axis = Array.from({length: Math.round((top-bottom)/step)+1}, (_,i)=>bottom+i*step);
  const width = Math.max(760, scores.length*43+52);
  const plotStart = 46;
  const spacing = (width - plotStart - 14)/scores.length;
  const x = (i:number) => plotStart+spacing*(i+0.5);
  const y = (value:number) => 10+158*(top-value)/(top-bottom);
  const barWidth = Math.min(19,spacing*0.29);
  const bar = (center:number, value:number, className:string) =>
    <rect className={className} x={center-barWidth/2} y={Math.min(y(value),y(0))}
      width={barWidth} height={Math.max(1, Math.abs(y(value)-y(0)))}/>;
  const outcomeLabel = {W:"Win",L:"Loss",T:"Tie"};
  return <div className="matchup-score-chart">
    <nav aria-label="Performance chart views" className="transaction-views">
      {modes.map(label=><button key={label} type="button" aria-pressed={mode===label}
        aria-current={mode===label?"true":undefined} onClick={()=>setMode(label)}>{label}</button>)}
    </nav>
    <p className="score-chart-key">{margin?"Points for minus points against":trend
      ? `Observed points for${average===undefined?"":" / Dashed line: season average"}`
      : <><span>Points for</span><span>Points against</span></>}</p>
    <div className="score-chart-scroll">
      <div className="score-chart-canvas" style={{minWidth:scores.length*40+60}}>
        <svg viewBox={`0 0 ${width} 178`} role="img" aria-label={`${mode} across reconciled matchups`}>
          {axis.map(value=><g key={value}>
            <line x1={plotStart} x2={width-14} y1={y(value)} y2={y(value)} className={value===0?"score-axis-zero":"score-axis"}/>
            <text x={plotStart-7} y={y(value)+4} textAnchor="end">{Number(value.toPrecision(6))}</text>
          </g>)}
          {trend && average!==undefined && <line x1={plotStart} x2={width-14} y1={y(average)} y2={y(average)} className="score-average"/>}
          {trend && <polyline points={scores.map((row,i)=>`${x(i)},${y(row.points)}`).join(" ")} className="score-trend"/>}
          {scores.map((row,i)=><g key={row.period} onPointerEnter={()=>setSelectedPeriod(row.period)}>
            <rect x={x(i)-spacing/2} y={0} width={spacing} height={178} className={row===selected?"score-selected":"score-hit"}/>
            {trend ? <circle cx={x(i)} cy={y(row.points)} r={row===selected?5:3} className="score-for"/>
              : margin ? bar(x(i), row.points-row.against, row.points>row.against?"score-win":row.points<row.against?"score-loss":"score-against")
              : <>{bar(x(i)-barWidth*0.55,row.points,"score-for")}{bar(x(i)+barWidth*0.55,row.against,"score-against")}</>}
          </g>)}
        </svg>
        <div className="score-chart-periods" style={{gridTemplateColumns:`repeat(${scores.length}, minmax(0,1fr))`,paddingInline:`${plotStart/width*100}% ${14/width*100}%`}}>
          {scores.map(row=><button key={row.period} type="button" data-outcome={row.outcome}
            aria-label={`${weekLabel(row.weeks)} ${outcomeLabel[row.outcome]}, ${row.opponent}`}
            aria-pressed={row===selected} onFocus={()=>setSelectedPeriod(row.period)}
            onClick={()=>setSelectedPeriod(row.period)} onPointerEnter={()=>setSelectedPeriod(row.period)}>
            <b>{row.outcome}</b><span>{weekLabel(row.weeks)}</span>
          </button>)}
        </div>
      </div>
    </div>
    <div className="score-matchup-detail" aria-label="Selected matchup">
      <h3>{weekLabel(selected.weeks)} vs {selected.opponent} <small>{outcomeLabel[selected.outcome]}</small></h3>
      <p>{selected.points.toFixed(1)} PF / {selected.against.toFixed(1)} PA / {signed(selected.points-selected.against)} margin
        {average!==undefined && <> / {signed(selected.points-average)} vs season average</>}</p>
      {openMatchup && <button type="button" className="workspace-action" onClick={()=>openMatchup(selected.period)}>View matchup</button>}
    </div>
  </div>;
}
