import { useState } from "react";

type ScoreRow = {
  period: number; weeks: readonly number[]; opponent: string; outcome: "W" | "L" | "T";
  points: number; against: number; leagueAverage?: number;
};

const trendOptions = {
  manager: "Manager scoring",
  season: "Manager season average",
  league: "Weekly league average",
  opponent: "Opponent scoring",
} as const;
type Series = keyof typeof trendOptions;

const modes = ["Weekly scores", "Scoring margin", "Scoring trend"] as const;
const signed = (value: number) => `${value > 0 ? "+" : ""}${value.toFixed(1)}`;
export const weekLabel = (weeks: readonly number[]) => `W${weeks.join("/")}`;

export function MatchupScoreChart({ scores, average, openMatchup }: {
  scores: readonly ScoreRow[]; average?: number; openMatchup?: (period: number) => void;
}) {
  const [mode, setMode] = useState<typeof modes[number]>(modes[0]);
  const [visible,setVisible] = useState<Record<Series,boolean>>({manager:true,season:true,league:true,opponent:false});
  const [selectedPeriod, setSelectedPeriod] = useState<number>();
  const selected = scores.find(row => row.period === selectedPeriod) ?? scores[scores.length - 1];
  const margin = mode === "Scoring margin";
  const trend = mode === "Scoring trend";
  const series: Record<Exclude<Series,"season">, (number | undefined)[]> = {
    manager: scores.map(row=>row.points),
    league: scores.map(row=>row.leagueAverage),
    opponent: scores.map(row=>row.against),
  };
  const trendKeys = ["manager","league","opponent"] as const;
  const values = trend ? trendKeys.flatMap(key=>visible[key] ? series[key].filter((value): value is number=>value!==undefined) : [])
    : scores.flatMap(row=>margin ? [row.points-row.against] : [row.points,row.against]);
  if (trend && visible.season && average!==undefined) values.push(average);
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
    {trend ? <fieldset className="score-trend-options"><legend>Scoring trend series</legend>
      {(Object.keys(trendOptions) as Series[]).map(key=>{
        const available=key==="season" ? average!==undefined : series[key].some(value=>value!==undefined);
        return <label key={key} data-series={key}><input type="checkbox" checked={visible[key] && available}
          disabled={!available} onChange={e=>setVisible({...visible,[key]:e.target.checked})}/>
          {trendOptions[key]}{available?"":" (unavailable)"}</label>;
      })}
    </fieldset> : <p className="score-chart-key">{margin?"Points for minus points against"
      : <><span>Points for</span><span>Points against</span></>}</p>}
    <div className="score-chart-scroll">
      <div className="score-chart-canvas" style={{minWidth:scores.length*40+60}}>
        <svg viewBox={`0 0 ${width} 178`} role="img" aria-label={`${mode} across reconciled matchups`}>
          {axis.map(value=><g key={value}>
            <line x1={plotStart} x2={width-14} y1={y(value)} y2={y(value)} className={value===0?"score-axis-zero":"score-axis"}/>
            <text x={plotStart-7} y={y(value)+4} textAnchor="end">{Number(value.toPrecision(6))}</text>
          </g>)}
          {trend && visible.season && average!==undefined && <line x1={plotStart} x2={width-14}
            y1={y(average)} y2={y(average)} className="score-average"/>}
          {trend && trendKeys.map(key=>visible[key] && <g key={key} className={`score-series-${key}`}>
            {series[key].map((value,i)=>{
              if(value===undefined)return null;
              const previous=series[key][i-1];
              const comparable=previous!==undefined && scores[i-1].weeks.length===scores[i].weeks.length;
              return <g key={scores[i].period}>
                {comparable && <line x1={x(i-1)} y1={y(previous)} x2={x(i)} y2={y(value)}/>}
                <circle cx={x(i)} cy={y(value)} r={scores[i]===selected?4:2.5}/>
              </g>;
            })}
          </g>)}
          {scores.map((row,i)=><g key={row.period} onPointerEnter={()=>setSelectedPeriod(row.period)}>
            <rect x={x(i)-spacing/2} y={0} width={spacing} height={178} className={row===selected?"score-selected":"score-hit"}/>
            {trend ? null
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
        {average!==undefined && <> / {signed(selected.points-average)} vs season average</>}
        {trend && <> / {selected.leagueAverage===undefined?"League average unavailable":`${selected.leagueAverage.toFixed(1)} league average`}</>}</p>
      {openMatchup && <button type="button" className="workspace-action" onClick={()=>openMatchup(selected.period)}>View matchup</button>}
    </div>
  </div>;
}
