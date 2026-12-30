import {useState} from "react";
import {MapContainer,TileLayer,CircleMarker} from "react-leaflet";
import {ArrowDown,ArrowUpRight,Activity,MapPin,Network,Route as RouteIcon,Timer,ShieldCheck} from "lucide-react";
import Demo from "./Demo";
import {algorithms,branches,graph,ml,refs,repo,resources,rq2} from "./data";

const nav=[
  ["The challenge","challenge"],
  ["Our approach","method"],
  ["Algorithms","algorithms"],
  ["Findings","results"],
  ["Route lab","demo"],
  ["People","team"],
  ["Sources","sources"]
];

const algorithmNotes:Record<string,{formula:string;detail:string;tag:string}>={
  "Dijkstra":{
    formula:"f(n) = g(n)",
    detail:"Expands the node with the lowest accumulated cost. It is our same-scenario reference for an optimal travel-time route.",
    tag:"Reference method"
  },
  "A*":{
    formula:"f(n) = g(n) + h(n)",
    detail:"Adds a lower-bound estimate of the remaining travel time using a conservatively scaled Haversine heuristic.",
    tag:"Geographic heuristic"
  },
  "WA* · 1.5":{
    formula:"f(n) = g(n) + 1.5h(n)",
    detail:"Gives the heuristic more influence than standard A*. It can reduce search effort, but may trade away route optimality.",
    tag:"Weighted search"
  },
  "WA* · 2.0":{
    formula:"f(n) = g(n) + 2.0h(n)",
    detail:"Uses an even stronger heuristic weight. It explored fewer nodes in this benchmark, with a larger empirical route gap.",
    tag:"Weighted search"
  },
  "A*-ML":{
    formula:"f(n) = g(n) + hML(n)",
    detail:"Uses a learned estimate of remaining travel time. Model prediction and inference overhead are measured separately.",
    tag:"Experimental heuristic"
  }
};

function SectionHeading({index,kicker,title,description}:{index:string;kicker:string;title:string;description:string}){
  return <div className="section-heading">
    <div className="section-heading-aside"><span>{index}</span><i/></div>
    <div className="section-heading-main">
      <p className="eyebrow">{kicker}</p>
      <h2>{title}</h2>
      <p className="section-intro">{description}</p>
    </div>
  </div>;
}

function HanoiMap(){
  return <figure className="hero-map">
    <div className="hero-map-label"><span><i/> STUDY AREA</span><span>21.0285° N · 105.8542° E</span></div>
    <div className="hero-map-window">
      <MapContainer center={[21.0285,105.8542]} zoom={12} scrollWheelZoom={false} className="hero-leaflet">
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>
        <CircleMarker center={[21.0285,105.8542]} radius={7} pathOptions={{color:"#f7f4eb",weight:2,fillColor:"#d66c48",fillOpacity:1}}/>
        <CircleMarker center={[21.0126,105.8678]} radius={4} pathOptions={{color:"#f7f4eb",weight:1,fillColor:"#315e50",fillOpacity:1}}/>
      </MapContainer>
      <div className="map-callout map-callout-one"><b>HN</b><span>HÀ NỘI</span></div>
      <div className="map-callout map-callout-two"><i/> ROAD NETWORK</div>
    </div>
    <figcaption><span>{graph.nodes.toLocaleString()} nodes · {graph.roads.toLocaleString()} road records</span><span>Study-area context only. No route is shown here.</span></figcaption>
  </figure>;
}

function RouteSketch(){
  return <div className="route-sketch">
    <div className="route-sketch-top"><span>ROUTE CHOICE / CONCEPT</span><span>ILLUSTRATIVE, NOT MEASURED DATA</span></div>
    <svg viewBox="0 0 560 260" role="img" aria-label="Conceptual illustration comparing a shorter route through congestion with a longer alternative">
      <g className="sketch-grid">
        <path d="M0 50H560M0 105H560M0 160H560M0 215H560"/>
        <path d="M65 0V260M155 0V260M245 0V260M335 0V260M425 0V260M515 0V260"/>
      </g>
      <g className="sketch-roads">
        <path d="M25 225L95 176L156 194L224 131L280 145L340 90L407 104L520 30"/>
        <path d="M25 225L103 239L175 222L249 239L326 196L400 211L520 30"/>
        <path d="M25 225L77 120L158 92L238 104L322 52L410 63L520 30"/>
        <path d="M95 176L77 120M156 194L158 92M224 131L238 104M280 145L249 239M340 90L322 52M407 104L410 63"/>
      </g>
      <path className="route-short" d="M25 225L95 176L156 194L224 131L280 145L340 90L407 104L520 30"/>
      <path className="route-alt" d="M25 225L103 239L175 222L249 239L326 196L400 211L520 30"/>
      <g className="route-points">
        <circle cx="25" cy="225" r="8"/><circle cx="520" cy="30" r="8"/>
      </g>
      <g className="route-point-labels">
        <text x="25" y="252">START</text><text x="520" y="13" textAnchor="end">HOSPITAL</text>
      </g>
      <g className="traffic-mark"><circle cx="280" cy="145" r="17"/><path d="M280 135V147M280 153V155"/></g>
    </svg>
    <div className="route-sketch-legend">
      <span><i className="legend-short"/> Shorter distance · may be slower</span>
      <span><i className="legend-alt"/> Alternative · may save time</span>
      <span><i className="legend-alert"/> Simulated congestion</span>
    </div>
  </div>;
}

function App(){
  const [menuOpen,setMenuOpen]=useState(false);
  const maxRuntime=Math.max(...algorithms.map(a=>a.median));
  const maxExpansion=Math.max(...algorithms.map(a=>a.exp));
  return <div className="urban-site">
    <div className="utility-bar">
      <span>COSE202 / GROUP 09</span>
      <span>FOREIGN TRADE UNIVERSITY <b>·</b> HANOI, VIET NAM</span>
      <span>RESEARCH NOTES / 2026</span>
    </div>
    <header className="urban-header">
      <a className="urban-brand" href="#top"><span className="brand-mark"><RouteIcon size={20}/></span><span>RouteLab<small>URBAN RESPONSE LAB</small></span></a>
      <button className="urban-menu" onClick={()=>setMenuOpen(!menuOpen)} aria-label="Toggle navigation">{menuOpen?"Close":"Menu"}</button>
      <nav className={menuOpen?"urban-nav is-open":"urban-nav"}>
        {nav.map(([label,id])=><a key={id} href={"#"+id} onClick={()=>setMenuOpen(false)}>{label}</a>)}
      </nav>
      <a className="urban-github" href={repo} target="_blank" rel="noreferrer">Repository <ArrowUpRight size={15}/></a>
    </header>

    <main id="top">
      <section className="urban-hero" id="challenge">
        <div className="hero-copy">
          <div className="hero-kicker"><span className="live-dot"/> STUDENT RESEARCH / HANOI</div>
          <h1>When every minute matters, <em>which road</em> should we take?</h1>
          <p className="hero-description">A study of ambulance route optimization under simulated urban traffic — comparing the shortest path with the fastest estimated journey.</p>
          <div className="hero-actions">
            <a className="button-primary" href="#demo">Explore the route lab <ArrowUpRight size={16}/></a>
            <a className="text-action" href="#results">See what we found <ArrowDown size={15}/></a>
          </div>
          <div className="hero-byline">
            <span>RESEARCH TEAM</span>
            <strong>Trung Dương · Chu Thị Kim Xuyến · Phạm Thị Ngọc Minh</strong>
            <small>Faculty of Technology and Data Science · Foreign Trade University</small>
          </div>
        </div>
        <HanoiMap/>
        <div className="hero-bottomline"><span>01 / THE CHALLENGE</span><span>ROUTE OPTIMIZATION UNDER SIMULATED TRAFFIC</span><span>SCROLL TO EXPLORE ↓</span></div>
      </section>

      <section className="study-strip" aria-label="Study overview">
        <div className="study-strip-label">THE STUDY<br/><span>AT A GLANCE</span></div>
        <div className="study-stat"><strong>30</strong><span>origin–destination<br/>pairs</span></div>
        <div className="study-stat"><strong>05</strong><span>algorithm<br/>configurations</span></div>
        <div className="study-stat"><strong>03</strong><span>traffic<br/>scenarios</span></div>
        <div className="study-stat study-stat-wide"><strong>1,350</strong><span>benchmark runs<br/>in total</span></div>
        <div className="study-strip-end"><Activity size={17}/><span>CONTROLLED<br/>EXPERIMENT</span></div>
      </section>

      <section className="urban-section problem-section">
        <SectionHeading index="01" kicker="THE CHALLENGE" title="The shortest route isn't always the quickest." description="A road that looks close on the map can become the slow option when traffic builds up. We wanted to understand how much route choice changes when the objective shifts from distance to estimated travel time."/>
        <div className="problem-grid">
          <div className="problem-copy">
            <p>We represented Hanoi roads as connected, one-way and two-way road segments. Each segment has a distance and an assumed travel speed. For the experiment, we changed selected speeds or closed selected roads, then calculated routes under the same conditions.</p>
            <p>The comparison has two parts: how much work each search method needs to find a route, and how route choices change when the goal is to minimize estimated travel time instead of distance.</p>
            <div className="research-questions">
              <div><span>RQ 01</span><p>How do Dijkstra, A* and Weighted A* compare in runtime, node expansions and route quality under simulated traffic?</p></div>
              <div><span>RQ 02</span><p>When traffic is congested, what changes when the route is chosen by estimated travel time instead of distance?</p></div>
            </div>
          </div>
          <RouteSketch/>
        </div>
      </section>

      <section className="urban-section method-section" id="method">
        <SectionHeading index="02" kicker="THE METHOD" title="One network. Three conditions. Five ways to search." description="Every algorithm received the same road graph, test trips and traffic events. We kept the comparison matched so the results could be read side by side."/>
        <div className="method-rail">
          <div className="method-rail-line"/>
          {[
            ["01","Build the road graph","A frozen OpenStreetMap snapshot becomes a directed network of road segments."],
            ["02","Assign travel-time costs","Distance and assumed speed are converted into a cost measured in seconds."],
            ["03","Apply traffic events","Normal-speed, congestion and road-closure scenarios change edge costs or availability."],
            ["04","Run five configurations","Dijkstra, A*, two Weighted A* settings and an experimental A*-ML heuristic."],
            ["05","Compare the outcomes","Runtime, node expansions, route distance, estimated travel time and route gap."],
            ["06","Validate the records","Directed edges, closures, distance, ETA and Dijkstra oracle comparisons are checked."]
          ].map(([num,title,body])=><article className="method-stop" key={num}><span className="method-stop-number">{num}</span><div><h3>{title}</h3><p>{body}</p></div></article>)}
        </div>
        <div className="model-band">
          <div><span>ROAD NETWORK</span><strong>G = (V, E)</strong><p>V: road nodes · E: directed road segments</p></div>
          <div><span>TRAVEL-TIME COST</span><strong>c(e) = 3600 × d(e) / v(e)</strong><p>Distance in km · speed in km/h · cost in seconds</p></div>
          <div><span>SCENARIO SPEEDS</span><strong>40 / 12 km/h</strong><p>Normal and congestion assumptions, not live readings</p></div>
        </div>
        <div className="graph-stamp"><div><Network size={18}/><span>FROZEN GRAPH SNAPSHOT</span></div><strong>{graph.id}</strong><span>{graph.nodes.toLocaleString()} nodes / {graph.roads.toLocaleString()} road records / {graph.arcs.toLocaleString()} directed arcs</span><small>SHA-256: {graph.sha} · Approved for D05 benchmark use, not operational deployment.</small></div>
      </section>

      <section className="urban-section algorithm-section" id="algorithms">
        <SectionHeading index="03" kicker="THE SEARCH METHODS" title="Five configurations, different trade-offs." description="The main distinction is how much each method relies on the cost already travelled versus its estimate of the remaining route."/>
        <div className="algorithm-table">
          <div className="algorithm-table-head"><span>METHOD</span><span>SCORING RULE</span><span>HOW IT WORKS IN THIS STUDY</span></div>
          {algorithms.map((item,index)=>{
            const note=algorithmNotes[item.label];
            return <article className="algorithm-entry" key={item.label}>
              <div className="algorithm-name-cell"><span>0{index+1}</span><h3>{item.label}</h3><small>{note.tag}</small></div>
              <div className="algorithm-formula">{note.formula}</div>
              <p>{note.detail}</p>
            </article>;
          })}
        </div>
      </section>

      <section className="urban-section experiment-section">
        <SectionHeading index="04" kicker="THE TEST SET" title="A matched benchmark, not a live-road trial." description="Every configuration was evaluated on the same trips and traffic conditions, with repeated runs to make runtime comparisons less sensitive to a single measurement."/>
        <div className="experiment-layout">
          <div className="experiment-total"><span>MAIN BENCHMARK</span><strong>1,350</strong><p>30 trips × 3 scenarios × 3 repeats × 5 configurations</p></div>
          <div className="experiment-facts">
            <div><strong>30</strong><span>OD pairs</span><small>10 representative pairs per hospital</small></div>
            <div><strong>3</strong><span>traffic scenarios</span><small>Normal · Congestion · Closure</small></div>
            <div><strong>3</strong><span>repeats</span><small>For each algorithm and scenario</small></div>
            <div><strong>5</strong><span>configurations</span><small>Dijkstra, A*, WA* 1.5, WA* 2.0, A*-ML</small></div>
          </div>
        </div>
        <p className="fine-print">Runtime and expansion summaries include no-route runs. ETA and route-gap summaries use reachable runs only. P95 uses the nearest-rank method.</p>
      </section>

      <section className="findings-section" id="results">
        <div className="findings-inner">
          <SectionHeading index="05" kicker="THE FINDINGS" title="What changed when we optimized for time?" description="These numbers describe this frozen graph and test set. They are not real ambulance arrival times or predictions of live traffic."/>
          <div className="validation-banner"><ShieldCheck size={18}/><span><strong>Technical validation passed</strong><small>D06 technical checks recorded 21 December 2026 · Final team review pending</small></span></div>
          <div className="hero-findings">
            <div className="primary-finding"><span>CONGESTION / PAIRED ROUTE COMPARISON</span><strong>28<small>/30</small></strong><h3>trips had a lower estimated travel time when optimized for ETA.</h3><p>On average, the time-optimized route was slightly longer than the distance-optimized route.</p></div>
            <div className="secondary-findings">
              <div><span>MEAN ETA SAVED</span><strong>17.09 <small>sec</small></strong></div>
              <div><span>MEAN EXTRA DISTANCE</span><strong>0.0415 <small>km</small></strong></div>
              <div><span>RELATIVE ETA SAVING</span><strong>4.84<small>%</small></strong></div>
              <div><span>RELATIVE DISTANCE INCREASE</span><strong>1.12<small>%</small></strong></div>
            </div>
          </div>
          <div className="scenario-results">
            <div className="scenario-results-heading"><h3>Paired results by traffic condition</h3><span>REACHABLE PAIRS ONLY</span></div>
            {rq2.map(row=><div className="scenario-result-row" key={row.scenario}><span>{row.scenario}<small>{row.reachable}/{row.n} reachable</small></span><div className="scenario-track"><i style={{width:row.rate+"%"}}/></div><strong>{row.improved}/{row.reachable}</strong></div>)}
            <p className="fine-print">Three pairs in the closure scenario had no route. Under the configured assumptions, the normal and closure comparisons showed no objective-driven ETA improvement.</p>
          </div>
          <div className="benchmark-summary">
            <div className="benchmark-summary-heading"><div><span>OVERALL BENCHMARK</span><h3>How the five methods performed</h3></div><small>n = 270 per configuration for runtime and expansions</small></div>
            <div className="benchmark-cards">
              <div><span>COMPLETED RUNS</span><strong>1,350</strong></div>
              <div><span>REACHABLE</span><strong>1,305</strong></div>
              <div><span>NO ROUTE</span><strong>45</strong></div>
              <div><span>ERRORS</span><strong>0</strong></div>
            </div>
            <div className="charts-grid">
              <div className="benchmark-chart"><h4>Median query runtime</h4><p>Milliseconds · lower is faster</p>{algorithms.map(a=><div className="bench-bar" key={a.label}><span>{a.label}</span><div><i style={{width:Math.max(1,a.median/maxRuntime*100)+"%"}}/></div><b>{a.median.toLocaleString("en-US",{maximumFractionDigits:1})} ms</b></div>)}<small>Query time includes preparation and search, not ambulance travel time.</small></div>
              <div className="benchmark-chart"><h4>Mean node expansions</h4><p>Expanded nodes · lower means less search effort</p>{algorithms.map(a=><div className="bench-bar" key={a.label}><span>{a.label}</span><div><i style={{width:Math.max(1,a.exp/maxExpansion*100)+"%"}}/></div><b>{Math.round(a.exp).toLocaleString()}</b></div>)}<small>Includes completed no-route runs.</small></div>
            </div>
            <div className="benchmark-table-wrap"><div className="benchmark-table-label">FULL CONFIGURATION SUMMARY</div><div className="benchmark-table-scroll"><table><thead><tr><th>Method</th><th>Median</th><th>P95</th><th>Mean expansions</th><th>Median ETA</th><th>Mean gap</th><th>Oracle matches</th></tr></thead><tbody>{algorithms.map(a=><tr key={a.label}><th>{a.label}</th><td>{a.median.toFixed(2)} ms</td><td>{a.p95.toFixed(2)} ms</td><td>{Math.round(a.exp).toLocaleString()}</td><td>{a.eta.toFixed(2)} s</td><td>{a.gap.toFixed(2)}%</td><td>{a.matches}</td></tr>)}</tbody></table></div><p>ETA and route gap use 261 reachable runs per configuration. The oracle is same-scenario time-optimal Dijkstra.</p></div>
          </div>
          <div className="finding-notes">
            <article><span>01 / CLASSICAL SEARCH</span><h3>A* searched less, but took longer.</h3><p>A* reduced mean node expansions by about 73.8% compared with Dijkstra and matched the oracle on all reachable runs. Its median query runtime was higher in the recorded environment.</p></article>
            <article><span>02 / WEIGHTED SEARCH</span><h3>Fewer expansions came with a route-quality trade-off.</h3><p>WA* 2.0 had the fewest mean expansions (about 741), but its mean empirical route gap was 6.55%. This is not a formal suboptimality bound.</p></article>
            <article><span>03 / MACHINE-LEARNING HEURISTIC</span><h3>Inference cost outweighed the reduction in search.</h3><p>A*-ML used about 34.3% fewer mean expansions than A*, but its median query runtime was about 15.8 times higher. Model inference represented about 92.0% of query time.</p></article>
          </div>
          <div className="ml-diagnostics">
            <div><span>A*-ML / 87 UNIQUE REACHABLE SAMPLES</span><h3>Prediction accuracy alone does not make a safe heuristic.</h3><p>The learned estimate had lower prediction error than the geographic baseline, but still overestimated remaining travel time in many cases. It has no admissibility or optimality guarantee.</p></div>
            <div className="ml-diagnostic-values"><div><span>ML heuristic MAE</span><strong>{ml.mae} s</strong><small>Geographic baseline: {ml.geoMae} s</small></div><div><span>Overestimation</span><strong>{ml.over}%</strong><small>{ml.overCount} of 87 samples</small></div><div><span>Mean inference</span><strong>{ml.inference} ms</strong><small>609,471 predictions</small></div><div><span>Inference share</span><strong>{ml.share}%</strong><small>Of total query time</small></div></div>
            <p className="fine-print">There was no matched cache-disabled ML control. The ML version is an approximate research extension.</p>
          </div>
          <div className="validation-record"><div><span>A04 / INDEPENDENT ROUTE VALIDATION</span><h3>1,350 route records checked independently</h3><p>Provenance, directed edges, closures, distance, ETA, no-route handling and Dijkstra oracle comparisons.</p><a href={repo+"/blob/feature/A04-route-validation/docs/a04/A04_ROUTE_VALIDATION_REPORT.md"} target="_blank" rel="noreferrer">Read the A04 validation report <ArrowUpRight size={14}/></a></div><div><strong>1,350 / 1,350<small>route records</small></strong><strong>7 / 7<small>output checksums</small></strong><strong>90 / 90<small>oracle pairs</small></strong><strong>0<small>validation issues</small></strong></div></div>
        </div>
      </section>

      <section className="route-lab-section" id="demo">
        <div className="route-lab-heading"><div><span>06 / INTERACTIVE ROUTE LAB</span><h2>Put the route choices to the test.</h2><p>Change a hospital case, switch the algorithm or simulate congestion. The map shows the route returned by the connected project API.</p></div><div className="route-lab-aside"><MapPin size={17}/><span>HANOI ROAD NETWORK<br/>MODELLED CONDITIONS</span></div></div>
        <div className="route-lab-disclaimer">This demo uses assumed speeds and simulated traffic. It is a research prototype, not a live dispatch or real-time traffic service.</div>
        <Demo/>
      </section>

      <section className="urban-section limitations-section">
        <SectionHeading index="07" kicker="SCOPE & LIMITATIONS" title="What this experiment can — and cannot — tell us." description="The results should be read within the limits of the graph, sampled trips and assumptions used in this study."/>
        <div className="limits-grid">
          <article><span>WHAT WE MODELLED</span><h3>Current limits</h3><ul><li>Traffic uses assumed speeds and seeded closures; no live or predictive traffic data.</li><li>The frozen OSM graph is approved for the D05 benchmark, not real-world operation.</li><li>Turn restrictions, ambulance access, hospital eligibility and capacity are not fully modelled.</li><li>Snapping uncertainty remains; TC03 start snapping was reported at roughly 385 m in an integration record.</li><li>The hospital holdout had historical exposure in earlier A03 evaluations; it is not a pristine unseen test set.</li><li>A*-ML overestimated on 80.46% of 87 prediction samples and has no admissibility guarantee.</li></ul></article>
          <article><span>WHERE TO GO NEXT</span><h3>Further work</h3><ul><li>Evaluate dynamic rerouting with measured traffic data.</li><li>Improve road-access, turn-restriction and hospital-entry modelling.</li><li>Reduce ML inference overhead and investigate stronger heuristic guarantees.</li><li>Evaluate time-budgeted ARA* only after validated implementation.</li><li>Expand geographic and scenario coverage before considering operational use.</li></ul></article>
        </div>
        <div className="scope-warning"><ShieldCheck size={18}/><p>These results describe modelled routes and computational performance. They do not establish actual ambulance arrival times, clinical outcomes or deployment readiness.</p></div>
      </section>

      <section className="urban-section people-section" id="team">
        <SectionHeading index="08" kicker="THE PEOPLE BEHIND THE WORK" title="A student team, one shared question." description="RouteLab is a COSE202 Group 9 project at Foreign Trade University, combining road-network modelling, search algorithms and controlled experiments."/>
        <div className="people-layout">
          <div className="people-intro"><span>COSE202 / GROUP 09</span><h3>Research is a team effort.</h3><p>From preparing the graph to validating route records, the work was built in stages and reviewed against a shared experimental protocol.</p></div>
          <div className="people-list"><div><span>01</span><strong>Build the road model</strong><small>Represent Hanoi roads as a directed graph from a frozen OpenStreetMap snapshot.</small></div><div><span>02</span><strong>Set the conditions</strong><small>Prepare normal-speed, congestion and road-closure scenarios.</small></div><div><span>03</span><strong>Compare the methods</strong><small>Run five configurations on matched origin–destination pairs.</small></div><div><span>04</span><strong>Check the records</strong><small>Validate route edges, distance, ETA and oracle comparisons.</small></div></div>
        </div>
        <div className="team-credits"><span>THE RESEARCH TEAM</span><p>Trung Dương <i>·</i> Chu Thị Kim Xuyến <i>·</i> Phạm Thị Ngọc Minh</p><small>Faculty of Technology and Data Science · Foreign Trade University</small></div>
      </section>

      <section className="urban-section sources-section" id="sources">
        <SectionHeading index="09" kicker="SOURCES & REPRODUCIBILITY" title="Open work. Traceable results." description="The website brings together results from separate project branches. Source code, benchmark records and validation reports are available in the repository."/>
        <div className="sources-grid">
          <div><span>01 / PROJECT BRANCHES</span>{branches.map(b=><a key={b.name} href={b.url} target="_blank" rel="noreferrer">{b.name}<ArrowUpRight size={13}/></a>)}<a href={repo} target="_blank" rel="noreferrer">Main repository<ArrowUpRight size={13}/></a></div>
          <div><span>02 / RESEARCH RECORDS</span>{resources.map(r=><a key={r[0]} href={r[1]} target="_blank" rel="noreferrer"><span><strong>{r[0]}</strong><small>{r[2]}</small></span><ArrowUpRight size={13}/></a>)}</div>
          <div><span>03 / ACADEMIC REFERENCES</span>{refs.map(r=><div className="reference-entry" key={r[0]}><strong>{r[0]}</strong><p>{r[1]}</p>{r[2]?<a href={r[2]} target="_blank" rel="noreferrer">Read DOI <ArrowUpRight size={12}/></a>:<small>Background reference</small>}</div>)}</div>
        </div>
        <div className="reproducibility"><span>GRAPH SHA-256</span><code>{graph.sha}</code><a href={repo+"/tree/feature/D06-summary/docs/d06"} target="_blank" rel="noreferrer">Open D06 evidence <ArrowUpRight size={14}/></a></div>
        <p className="copyright-note">Road network and map tiles: © OpenStreetMap contributors · ODbL 1.0. Research conclusions remain limited to the stated graph, cases and simulated conditions.</p>
      </section>
    </main>

    <footer className="urban-footer"><a className="urban-brand" href="#top"><span className="brand-mark"><RouteIcon size={18}/></span><span>RouteLab<small>URBAN RESPONSE LAB</small></span></a><p>Built as a student research prototype.<br/>Not an emergency dispatch service.</p><a href={repo} target="_blank" rel="noreferrer">View source repository <ArrowUpRight size={14}/></a></footer>
  </div>;
}
export default App;
