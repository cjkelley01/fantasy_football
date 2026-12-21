
import {useId} from "react";
import type {ReactNode} from "react";
import {formatPairedProbabilityPoints} from "./lib/pairedProbability";
import type {TeamScenarioResult} from "./types/api";

export function SavedDecisionSummary({move,impact,interpretation,trust,unresolved}:{
  move:ReactNode; impact:ReactNode; interpretation:ReactNode; trust:ReactNode; unresolved:ReactNode;
}) {
  const heading=useId();
  return <section className="scenario-analysis saved-decision" aria-labelledby={heading}>
    <h2 id={heading}>Decision summary</h2>
    <h3>Move evaluated</h3>{move}
    <h3>Roster and modeled impact</h3>{impact}
    <h3>What the evidence establishes</h3>{interpretation}
    <h3>Coverage, precision and freshness</h3>{trust}
    <h3>What remains unresolved</h3>{unresolved}
  </section>;
}

export function SavedTeamImpact({name,impact}:{name:string;impact?:TeamScenarioResult}) {
  return <div className="table-wrap"><table>
    <caption>Modeled season impact for {name}</caption>
    <thead><tr><th scope="col">Outcome</th><th scope="col">Before</th><th scope="col">After</th>
      <th scope="col">Change (pp)</th><th scope="col">Paired interval (pp)</th><th scope="col">Direction</th></tr></thead>
    <tbody>{([["Playoffs",impact?.playoff_qualification],["Championship",impact?.championship]] as const).map(([label,metric])=>
      <tr key={label}><th scope="row">{label}</th>{metric ? <>
        <td>{(metric.baseline_probability*100).toFixed(2)}%</td><td>{(metric.scenario_probability*100).toFixed(2)}%</td>
        <td>{formatPairedProbabilityPoints(metric.difference_probability_points)}</td>
        <td>{formatPairedProbabilityPoints(metric.interval_lower_probability_points)} to {formatPairedProbabilityPoints(metric.interval_upper_probability_points)}</td>
        <td>{metric.interval_lower_probability_points>0?"Increase":metric.interval_upper_probability_points<0?"Decrease":"Inconclusive"}</td>
      </> : <td colSpan={5}>Impact unavailable</td>}</tr>)}</tbody>
  </table></div>;
}
