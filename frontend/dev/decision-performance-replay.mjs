import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import {chromium} from 'playwright-core';
const raw=await readFile(new URL('./fixture-server.mjs',import.meta.url),'utf8');
const {snapshot,health}=vm.runInNewContext(raw.slice(raw.indexOf('const mode'),raw.indexOf('createServer((request'))+
  '\n;({snapshot,health});',{process:{env:{}}});
const week=snapshot.first_simulation_week;
snapshot.live_scoring={current_scoring_period:week,last_fully_completed_period:week-1,
  next_fully_unplayed_period:week,supported_simulation_week:week,partial_week_simulation_required:false,
  weeks:[{scoring_week:week,status:'unplayed'}]};
const managers={snapshot_id:snapshot.snapshot_id,default_team_id:1,choices:[
  {manager_id:'one',display_name:'Avery',team_id:1,is_primary:true},
  {manager_id:'eight',display_name:'Casey',team_id:8,is_primary:true}]};
const mime={'.html':'text/html','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml','.woff2':'font/woff2'};
const server=createServer(async(req,res)=>{
  const path=new URL(req.url,'http://localhost').pathname;
  const file=path.startsWith('/assets/')?path:'/index.html';
  try {res.setHeader('Content-Type',mime[file.slice(file.lastIndexOf('.'))]||'application/octet-stream');
    res.end(await readFile(new URL('../dist'+file,import.meta.url)));
  } catch {res.writeHead(404).end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin='http://127.0.0.1:'+server.address().port;
let browser;
try{
 browser=await chromium.launch({executablePath:process.env.FANTASYOS_EDGE_PATH ?? 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 const page=await browser.newPage({viewport:{width:1280,height:840}});
 const writes=[],lineups=[],errors=[],measurements=[];
 await page.addInitScript(()=>sessionStorage.setItem("fantasyos-decision-performance","1"));
 page.on("console",entry=>{
   if(entry.type()!=="info"||!entry.text().startsWith('{'))return;
   const measurement=JSON.parse(entry.text());
   if(measurement.contract==="fantasyos.decision-performance.v1")measurements.push(measurement);
 });
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',async route=>{
   const req=route.request(),url=new URL(req.url()),path=url.pathname;
   if(url.origin!==origin)return route.abort();
   if(!path.startsWith('/api/v1/'))return route.continue();
   if(req.method()!=='GET')writes.push([req.method(),path]);
   let value=null;
   if(path.endsWith('/health'))value=health;
   else if(path.endsWith('/snapshots'))value=[snapshot];
   else if(path.endsWith('/'+snapshot.snapshot_id))value=snapshot;
   else if(path.endsWith('/managers'))value=managers;
   else if(path.endsWith('/runs'))value=[];
   else if(path.endsWith('/weekly-lineup')){
     const team=Number(path.split('/').at(-2));lineups.push(team);
     value={snapshot_id:snapshot.snapshot_id,canonical_sha256:snapshot.canonical_sha256,team_id:team,
       scoring_week:week,matchup_period_id:week,retrieval_finished_at_utc:snapshot.retrieval_finished_at_utc,
       saved_starters:[],projected_starters:[],saved_projected_points:86,optimized_projected_points:91};
   }
   await route.fulfill({json:value});
 });
 await page.goto(origin+'/league/overview');
 await page.getByRole('heading',{name:'Weekly league outlook'}).waitFor();
 await page.waitForFunction(()=>document.querySelector('[aria-label="Current league standings"]')!==null);
 // Resolve the forecast eligibility read before navigating away.
 await page.getByText('No eligible active-snapshot forecast available.').waitFor({state:'attached'});
 assert.equal(lineups.length,0);
 await page.getByRole('button',{name:'Check lineups for The Audibles at North Harbor'}).click();
 await page.getByText('Projected gain: 5.00 points.').first().waitFor();
 assert.deepEqual(new Set(lineups),new Set([1,8]));
 await page.getByRole('button',{name:'The Audibles outlook'}).click();
 await page.getByRole('heading',{name:'The Audibles',exact:true}).waitFor();
 await page.getByText('No compatible saved forecast is available.').waitFor();
 await page.getByRole('button',{name:'Build a transaction plan'}).click();
 await page.getByRole('heading',{name:'Ordered transaction plan'}).waitFor();
 await page.reload();
 await page.getByRole('heading',{name:'Ordered transaction plan'}).waitFor();
 assert.equal(await page.getByRole('combobox',{name:'Manager perspective'}).inputValue(),JSON.stringify(['eight',8]));
 assert.deepEqual(writes,[]);assert.deepEqual(errors,[]);
 assert.deepEqual(measurements.map(row=>[row.workflow,row.mode]),[
   ["league_overview","initial_load"],["home","client_navigation"],
 ]);
 for(const measurement of measurements)console.log("DECISION_PERF "+JSON.stringify(measurement));
 console.log('Built Edge journey: read-only league landing, two explicit lineup reads, manager navigation, plan reload; zero writes.');
}finally{await browser?.close();server.close();}
