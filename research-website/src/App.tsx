import {useState} from "react";
import {MapContainer,TileLayer,CircleMarker} from "react-leaflet";
import {
  Activity,ArrowDown,ArrowUpRight,BarChart3,Clock3,Database,
  Gauge,Github,MapPin,Menu,Network,Route as RouteIcon,
  ShieldCheck,Timer,X,Zap
} from "lucide-react";
import Demo from "./Demo";
import {algorithms,branches,graph,ml,refs,repo as repository,resources,rq2} from "./data";

const navigation=[
  {id:"overview",label:"Overview",number:"01"},
  {id:"challenge",label:"The challenge",number:"02"},
  {id:"method",label:"Methodology",number:"03"},
  {id:"algorithms",label:"Algorithms",number:"04"},
  {id:"results",label:"Research findings",number:"05"},
  {id:"demo",label:"Route simulator",number:"06"},
  {id:"team",label:"Research team",number:"07"},
  {id:"sources",label:"Sources & evidence",number:"08"}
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

function SectionHeading({number,kicker,title,description}:{number:string;kicker:string;title:string;description:string}){
  return <div className="section-heading">
    <div className="section-heading-index"><span>{number}</span><i/></div>
    <div className="section-heading-copy">
      <p className="eyebrow">{kicker}</p>
      <h2>{title}</h2>
      <p>{description}</p>
    </div>
  </div>;
}

function HanoiMap(){
  return <div className="map-panel">
    <div className="map-panel-top">
      <div className="map-panel-title"><span className="signal-dot"/> <strong>HANOI ROAD NETWORK</strong><small>STUDY AREA / VIET NAM</small></div>
      <div className="map-panel-tools"><span><i/> OSM BASEMAP</span><span>21.0285° N · 105.8542° E</span></div>
    </div>
    <div className="map-viewport">
      <MapContainer center={[21.0285,105.8542]} zoom={12} scrollWheelZoom={false} className="hanoi-leaflet">
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>
        <CircleMarker center={[21.0285,105.8542]} radius={8} pathOptions={{color:"#d8fbff",weight:2,fillColor:"#55d8e7",fillOpacity:.95}}/>
        <CircleMarker center={[21.0126,105.8678]} radius={4} pathOptions={{color:"#bdeaf1",weight:1,fillColor:"#438cf3",fillOpacity:.9}}/>
      </MapContainer>
      <div className="map-coordinates"><span>21°01'43.0"N</span><span>105°51'15.1"E</span></div>
      <div className="map-note"><span className="signal-dot"/> CITY NETWORK / HÀ NỘI</div>
      <div className="map-scale"><i/><span>2 KM</span></div>
    </div>
    <div className="map-panel-bottom">
      <span>MAP DATA © OPENSTREETMAP CONTRIBUTORS · CARTO BASEMAP</span>
      <span>STUDY-AREA CONTEXT ONLY · NO ROUTE DISPLAYED</span>
    </div>
  </div>;
}

function RouteSketch(){
  return <div className="route-sketch">
    <div className="mini-panel-head"><span>ROUTE SELECTION / CONCEPT</span><span>ILLUSTRATIVE</span></div>
    <svg viewBox="0 0 560 250" role="img" aria-label="Conceptual comparison of a shorter congested route and a longer alternative route">
      <g className="sketch-grid">
        <path d="M0 45H560M0 95H560M0 145H560M0 195H560"/>
        <path d="M60 0V250M150 0V250M240 0V250M330 0V250M420 0V250M510 0V250"/>
      </g>
      <g className="sketch-roads">
        <path d="M25 213L93 164L158 181L225 122L282 136L342 82L409 96L520 28"/>
        <path d="M25 213L104 230L177 212L250 231L326 184L403 202L520 28"/>
        <path d="M25 213L78 111L160 83L239 95L323 46L411 58L520 28"/>
        <path d="M93 164L78 111M158 181L160 83M225 122L239 95M282 136L250 231M342 82L323 46M409 96L411 58"/>
      </g>
      <path className="route-short" d="M25 213L93 164L158 181L225 122L282 136L342 82L409 96L520 28"/>
      <path className="route-alt" d="M25 213L104 230L177 212L250 231L326 184L403 202L520 28"/>
      <g className="route-points"><circle cx="25" cy="213" r="8"/><circle cx="520" cy="28" r="8"/></g>
      <g className="route-point-labels"><text x="25" y="243">START</text><text x="520" y="12" textAnchor="end">HOSPITAL</text></g>
      <g className="traffic-mark"><circle cx="282" cy="136" r="17"/><path d="M282 126V138M282 144V146"/></g>
    </svg>
    <div className="route-sketch-legend">
      <span><i className="legend-short"/> SHORTER DISTANCE</span>
      <span><i className="legend-alt"/> ALTERNATIVE ROUTE</span>
      <span><i className="legend-alert"/> SIMULATED CONGESTION</span>
    </div>
  </div>;
}

function Sidebar({open,onClose}:{open:boolean;onClose:()=>void}){
  return <>
    {open&&<button className="sidebar-scrim" aria-label="Close navigation" onClick={onClose}/>}
    <aside className={open?"sidebar sidebar-open":"sidebar"}>
      <div className="sidebar-context">
        <span className="sidebar-label">WORKSPACE</span>
        <div className="workspace-chip"><span className="workspace-glyph"><RouteIcon size={17}/></span><span><strong>RouteLab</strong><small>HANOI / RESEARCH 01</small></span></div>
      </div>
      <div className="sidebar-nav-label">RESEARCH CONSOLE</div>
      <nav className="sidebar-nav">
        {navigation.map(item=><a key={item.id} href={"#"+item.id} onClick={onClose}>
          <span className="sidebar-nav-number">{item.number}</span><span>{item.label}</span><ArrowUpRight size={12}/>
        </a>)}
      </nav>
      <div className="sidebar-record">
        <span className="sidebar-label">DATASET SNAPSHOT</span>
        <strong>{graph.id}</strong>
        <div><span>GRAPH NODES</span><b>{graph.nodes.toLocaleString()}</b></div>
        <div><span>ROAD RECORDS</span><b>{graph.roads.toLocaleString()}</b></div>
        <div><span>DIRECTED ARCS</span><b>{graph.arcs.toLocaleString()}</b></div>
        <small>SHA-256 VERIFIED IN PROJECT RECORDS</small>
      </div>
      <div className="sidebar-footer">
        <span className="status-led"/> <span>CONTROLLED RESEARCH</span>
        <small>NOT A LIVE DISPATCH SYSTEM</small>
      </div>
    </aside>
  </>;
}

function App(){
  const [menuOpen,setMenuOpen]=useState(false);
  const maxRuntime=Math.max(...algorithms.map(a=>a.median));
  const maxExpansion=Math.max(...algorithms.map(a=>a.exp));
  return <div className="control-site" id="overview">
    <header className="topbar">
      <a href="#overview" className="topbar-brand"><span className="brand-symbol"><RouteIcon size={19}/></span><span>ROUTELAB<small>AMBULANCE ROUTE OPTIMIZATION · GROUP 09</small></span></a>
      <div className="topbar-center"><span className="topbar-breadcrumb">RESEARCH NETWORK <b>/</b> HÀ NỘI, VIET NAM</span><span className="topbar-divider"/><span className="topbar-period">COSE202 · GROUP 09</span></div>
      <div className="topbar-actions"><span className="environment-pill"><i/> STUDY ENVIRONMENT</span><a href={repository} target="_blank" rel="noreferrer" aria-label="Open GitHub repository"><Github size={17}/><span>GITHUB</span><ArrowUpRight size={12}/></a><button className="mobile-menu-button" onClick={()=>setMenuOpen(!menuOpen)} aria-label="Toggle menu">{menuOpen?<X size={18}/>:<Menu size={18}/>}</button></div>
    </header>

    <Sidebar open={menuOpen} onClose={()=>setMenuOpen(false)}/>

    <main className="main-workspace">
      <section className="overview-section">
        <div className="overview-heading">
          <div>
            <p className="eyebrow"><span className="signal-dot"/> URBAN MOBILITY / EMERGENCY RESPONSE STUDY</p>
            <h1>Find the route.<br/><em>Save the minutes.</em></h1>
            <p className="overview-slogan" aria-label="Every second. Every route. Every life."><span>EVERY SECOND.</span><span>EVERY ROUTE.</span><span>EVERY LIFE.</span></p>
            <p className="overview-deck">How should an ambulance move through Hanoi when the shortest road is not the fastest? RouteLab studies pathfinding algorithms under controlled congestion and road-closure scenarios.</p>
            <div className="overview-meta"><span><MapPin size={13}/> HÀ NỘI, VIET NAM</span><span><Database size={13}/> FROZEN OSM SNAPSHOT</span><span><Activity size={13}/> SIMULATED TRAFFIC</span></div>
          </div>
          <div className="overview-index">
            <span>FIELD STUDY</span><strong>01<span>/</span>08</strong><small>ROUTE OPTIMIZATION<br/>UNDER TRAFFIC CONDITIONS</small>
          </div>
        </div>

        <div className="network-layout">
          <HanoiMap/>
          <aside className="network-inspector">
            <div className="inspector-head"><span>NETWORK INTELLIGENCE</span><Activity size={16}/></div>
            <div className="inspector-city"><span>STUDY AREA</span><strong>Hà Nội</strong><small>Vietnam · Urban road graph</small></div>
            <div className="inspector-rule"/>
            <div className="inspector-stat"><span><Network size={14}/> ROAD NODES</span><strong>{graph.nodes.toLocaleString()}</strong></div>
            <div className="inspector-stat"><span><RouteIcon size={14}/> DIRECTED ARCS</span><strong>{graph.arcs.toLocaleString()}</strong></div>
            <div className="inspector-stat"><span><Database size={14}/> ROAD RECORDS</span><strong>{graph.roads.toLocaleString()}</strong></div>
            <div className="inspector-rule"/>
            <div className="inspector-foot"><span>GRAPH IDENTIFIER</span><code>{graph.id}</code><small>Approved for D05 benchmark use. Not for operational deployment.</small></div>
            <a className="inspector-link" href={repository+"/tree/feature/D06-summary/docs/d06"} target="_blank" rel="noreferrer">OPEN DATA EVIDENCE <ArrowUpRight size={13}/></a>
          </aside>
        </div>

        <div className="overview-stats">
          <div className="overview-stats-title"><span>EXPERIMENT PROFILE</span><small>CONTROLLED BENCHMARK</small></div>
          <div className="overview-stat"><strong>30</strong><span>ORIGIN–DESTINATION<br/>PAIRS</span></div>
          <div className="overview-stat"><strong>05</strong><span>ALGORITHM<br/>CONFIGURATIONS</span></div>
          <div className="overview-stat"><strong>03</strong><span>TRAFFIC<br/>SCENARIOS</span></div>
          <div className="overview-stat"><strong>1,350</strong><span>BENCHMARK<br/>RUNS</span></div>
          <div className="overview-stats-end"><span className="status-led"/> BENCHMARK DATA LOADED</div>
        </div>
      </section>

      <section className="research-section" id="challenge">
        <SectionHeading number="01" kicker="THE CHALLENGE" title="The shortest route isn't always the quickest." description="A road that looks close on the map can become the slow option when traffic builds up. We measured how route choice changes when the objective shifts from distance to estimated travel time."/>
        <div className="challenge-grid">
          <div className="challenge-copy">
            <p>We represented Hanoi roads as connected, one-way and two-way road segments. Each segment has a distance and an assumed travel speed. For the experiment, we changed selected speeds or closed selected roads, then calculated routes under the same conditions.</p>
            <p>The comparison has two parts: how much work each search method needs to find a route, and how route choices change when the goal is to minimize estimated travel time instead of distance.</p>
            <div className="research-questions">
              <div><span>RQ / 01</span><p>How do Dijkstra, A* and Weighted A* compare in runtime, node expansions and route quality under simulated traffic?</p></div>
              <div><span>RQ / 02</span><p>When traffic is congested, what changes when the route is chosen by estimated travel time instead of distance?</p></div>
            </div>
          </div>
          <RouteSketch/>
        </div>
      </section>

      <section className="research-section" id="method">
        <SectionHeading number="02" kicker="RESEARCH METHODOLOGY" title="One network. Three conditions. Five ways to search." description="Every algorithm received the same road graph, test trips and traffic events. We kept the comparison matched so the results could be read side by side."/>
        <div className="method-rail">
          {[
            ["01","Build the road graph","A frozen OpenStreetMap snapshot becomes a directed network of road segments."],
            ["02","Assign travel-time costs","Distance and assumed speed are converted into a cost measured in seconds."],
            ["03","Apply traffic events","Normal-speed, congestion and road-closure scenarios change edge costs or availability."],
            ["04","Run five configurations","Dijkstra, A*, two Weighted A* settings and an experimental A*-ML heuristic."],
            ["05","Compare the outcomes","Runtime, node expansions, route distance, estimated travel time and route gap."],
            ["06","Validate the records","Directed edges, closures, distance, ETA and Dijkstra oracle comparisons are checked."]
          ].map(([num,title,body])=><article className="method-step" key={num}><span>{num}</span><div><h3>{title}</h3><p>{body}</p></div><ArrowUpRight size={14}/></article>)}
        </div>
        <div className="model-parameters">
          <div><span>ROAD NETWORK</span><strong>G = (V, E)</strong><p>V: road nodes · E: directed road segments</p></div>
          <div><span>TRAVEL-TIME COST</span><strong>c(e) = 3600 × d(e) / v(e)</strong><p>Distance in km · speed in km/h · cost in seconds</p></div>
          <div><span>SCENARIO SPEEDS</span><strong>40 / 12 km/h</strong><p>Normal and congestion assumptions, not live readings</p></div>
        </div>
      </section>

      <section className="research-section" id="algorithms">
        <SectionHeading number="03" kicker="ALGORITHM CONFIGURATIONS" title="Five search strategies. Different trade-offs." description="The main distinction is how much each method relies on the cost already travelled versus its estimate of the remaining route."/>
        <div className="algorithm-console">
          <div className="algorithm-console-head"><span>METHOD / SCORING RULE / EXPERIMENT ROLE</span><span>05 CONFIGURATIONS</span></div>
          {algorithms.map((item,index)=>{
            const note=algorithmNotes[item.label];
            return <article className="algorithm-record" key={item.label}>
              <span className="algorithm-number">0{index+1}</span>
              <div className="algorithm-record-name"><h3>{item.label}</h3><small>{note.tag}</small></div>
              <div className="algorithm-formula">{note.formula}</div>
              <p>{note.detail}</p>
            </article>;
          })}
        </div>
      </section>

      <section className="research-section" id="results">
        <SectionHeading number="04" kicker="BENCHMARK & FINDINGS" title="What changes when the route is optimized for time?" description="These values describe the frozen Hanoi graph and test set. They are not real ambulance arrival times or predictions of live traffic."/>
        <div className="findings-hero">
          <div className="finding-primary"><span>CONGESTION / PAIRED ROUTE COMPARISON</span><strong>28<small>/30</small></strong><h3>trips had a lower estimated travel time when optimized for ETA.</h3><p>On average, the time-optimized route was slightly longer than the distance-optimized route.</p></div>
          <div className="finding-secondary">
            <div><span>MEAN ETA SAVED</span><strong>17.09 <small>sec</small></strong></div>
            <div><span>MEAN EXTRA DISTANCE</span><strong>0.0415 <small>km</small></strong></div>
            <div><span>RELATIVE ETA SAVING</span><strong>4.84<small>%</small></strong></div>
            <div><span>RELATIVE DISTANCE INCREASE</span><strong>1.12<small>%</small></strong></div>
          </div>
        </div>
        <div className="scenario-results">
          <div className="subsection-heading"><div><span>RQ / 02</span><h3>Paired results by traffic condition</h3></div><small>REACHABLE PAIRS ONLY</small></div>
          {rq2.map(row=><div className="scenario-result" key={row.scenario}><span>{row.scenario}<small>{row.reachable}/{row.n} reachable</small></span><div className="scenario-track"><i style={{width:row.rate+"%"}}/></div><strong>{row.improved}/{row.reachable}</strong></div>)}
          <p className="fine-print">Three pairs in the closure scenario had no route. Under the configured assumptions, the normal and closure comparisons showed no objective-driven ETA improvement.</p>
        </div>
        <div className="benchmark-console">
          <div className="benchmark-heading"><div><span>COMPUTATIONAL PERFORMANCE</span><h3>How the five methods performed</h3></div><small>n = 270 per configuration for runtime and expansions</small></div>
          <div className="benchmark-counts">
            <div><span>COMPLETED RUNS</span><strong>1,350</strong></div>
            <div><span>REACHABLE</span><strong>1,305</strong></div>
            <div><span>NO ROUTE</span><strong>45</strong></div>
            <div><span>ERRORS</span><strong>0</strong></div>
          </div>
          <div className="benchmark-charts">
            <div className="benchmark-chart"><h4>Median query runtime</h4><p>Milliseconds · lower is faster</p>{algorithms.map(a=><div className="benchmark-bar" key={a.label}><span>{a.label}</span><div><i style={{width:Math.max(1,a.median/maxRuntime*100)+"%"}}/></div><b>{a.median.toLocaleString("en-US",{maximumFractionDigits:1})} ms</b></div>)}<small>Query time includes preparation and search, not ambulance travel time.</small></div>
            <div className="benchmark-chart"><h4>Mean node expansions</h4><p>Expanded nodes · lower means less search effort</p>{algorithms.map(a=><div className="benchmark-bar" key={a.label}><span>{a.label}</span><div><i style={{width:Math.max(1,a.exp/maxExpansion*100)+"%"}}/></div><b>{Math.round(a.exp).toLocaleString()}</b></div>)}<small>Includes completed no-route runs.</small></div>
          </div>
          <div className="benchmark-table-wrap"><div className="benchmark-table-title">FULL CONFIGURATION SUMMARY</div><div className="benchmark-table-scroll"><table><thead><tr><th>Method</th><th>Median</th><th>P95</th><th>Mean expansions</th><th>Median ETA</th><th>Mean gap</th><th>Oracle matches</th></tr></thead><tbody>{algorithms.map(a=><tr key={a.label}><th>{a.label}</th><td>{a.median.toFixed(2)} ms</td><td>{a.p95.toFixed(2)} ms</td><td>{Math.round(a.exp).toLocaleString()}</td><td>{a.eta.toFixed(2)} s</td><td>{a.gap.toFixed(2)}%</td><td>{a.matches}</td></tr>)}</tbody></table></div><p>ETA and route gap use 261 reachable runs per configuration. The oracle is same-scenario time-optimal Dijkstra.</p></div>
        </div>
        <div className="finding-notes">
          <article><span>01 / CLASSICAL SEARCH</span><h3>A* searched less, but took longer.</h3><p>A* reduced mean node expansions by about 73.8% compared with Dijkstra and matched the oracle on all reachable runs. Its median query runtime was higher in the recorded environment.</p></article>
          <article><span>02 / WEIGHTED SEARCH</span><h3>Fewer expansions came with a route-quality trade-off.</h3><p>WA* 2.0 had the fewest mean expansions (about 741), but its mean empirical route gap was 6.55%. This is not a formal suboptimality bound.</p></article>
          <article><span>03 / MACHINE-LEARNING HEURISTIC</span><h3>Inference cost outweighed the reduction in search.</h3><p>A*-ML used about 34.3% fewer mean expansions than A*, but its median query runtime was about 15.8 times higher. Model inference represented about 92.0% of query time.</p></article>
        </div>
        <div className="ml-diagnostics">
          <div><span>A*-ML / 87 UNIQUE REACHABLE SAMPLES</span><h3>Prediction accuracy alone does not make a safe heuristic.</h3><p>The learned estimate had lower prediction error than the geographic baseline, but still overestimated remaining travel time in many cases. It has no admissibility or optimality guarantee.</p></div>
          <div className="ml-values"><div><span>ML heuristic MAE</span><strong>{ml.mae} s</strong><small>Geographic baseline: {ml.geoMae} s</small></div><div><span>Overestimation</span><strong>{ml.over}%</strong><small>{ml.overCount} of 87 samples</small></div><div><span>Mean inference</span><strong>{ml.inference} ms</strong><small>609,471 predictions</small></div><div><span>Inference share</span><strong>{ml.share}%</strong><small>Of total query time</small></div></div>
          <p className="fine-print">There was no matched cache-disabled ML control. The ML version is an approximate research extension.</p>
        </div>
        <div className="validation-record"><div><span>A04 / INDEPENDENT ROUTE VALIDATION</span><h3>1,350 route records checked independently</h3><p>Provenance, directed edges, closures, distance, ETA, no-route handling and Dijkstra oracle comparisons.</p><a href={repository+"/blob/feature/A04-route-validation/docs/a04/A04_ROUTE_VALIDATION_REPORT.md"} target="_blank" rel="noreferrer">Read the A04 validation report <ArrowUpRight size={13}/></a></div><div><strong>1,350 / 1,350<small>route records</small></strong><strong>7 / 7<small>output checksums</small></strong><strong>90 / 90<small>oracle pairs</small></strong><strong>0<small>validation issues</small></strong></div></div>
      </section>

      <section className="simulator-section" id="demo">
        <div className="simulator-heading"><div><span>05 / INTERACTIVE ROUTE SIMULATOR</span><h2>Route simulation laboratory.</h2><p>Configure a controlled test, run a pathfinding method and inspect the resulting route, distance and estimated travel time on the Hanoi road network.</p></div><div className="simulator-badge"><Gauge size={18}/><span>HANOI NETWORK<br/>MODELLED CONDITIONS</span></div></div>
        <div className="simulator-warning"><ShieldCheck size={16}/><p>Research prototype. Assumed speeds and simulated events only — not live dispatch or a real-time traffic service.</p></div>
        <Demo/>
      </section>

      <section className="research-section limitations-section">
        <SectionHeading number="06" kicker="SCOPE & LIMITATIONS" title="What this experiment can — and cannot — tell us." description="The findings should be read within the limits of the graph, sampled trips and assumptions used in this study."/>
        <div className="limits-grid">
          <article><span>WHAT WE MODELLED</span><h3>Current limits</h3><ul><li>Traffic uses assumed speeds and seeded closures; no live or predictive traffic data.</li><li>The frozen OSM graph is approved for the D05 benchmark, not real-world operation.</li><li>Turn restrictions, ambulance access, hospital eligibility and capacity are not fully modelled.</li><li>Snapping uncertainty remains; TC03 start snapping was reported at roughly 385 m in an integration record.</li><li>The hospital holdout had historical exposure in earlier A03 evaluations; it is not a pristine unseen test set.</li><li>A*-ML overestimated on 80.46% of 87 prediction samples and has no admissibility guarantee.</li></ul></article>
          <article><span>WHERE TO GO NEXT</span><h3>Further work</h3><ul><li>Evaluate dynamic rerouting with measured traffic data.</li><li>Improve road-access, turn-restriction and hospital-entry modelling.</li><li>Reduce ML inference overhead and investigate stronger heuristic guarantees.</li><li>Evaluate time-budgeted ARA* only after validated implementation.</li><li>Expand geographic and scenario coverage before considering operational use.</li></ul></article>
        </div>
        <div className="scope-warning"><ShieldCheck size={17}/><p>These results describe modelled routes and computational performance. They do not establish actual ambulance arrival times, clinical outcomes or deployment readiness.</p></div>
      </section>

      <section className="research-section people-section" id="team">
        <SectionHeading number="07" kicker="THE PEOPLE BEHIND THE WORK" title="A student team, one shared question." description="RouteLab is a COSE202 Group 9 project at Foreign Trade University, combining road-network modelling, search algorithms and controlled experiments."/>
        <div className="people-grid">
          <div className="people-intro"><span>COSE202 / GROUP 09</span><h3>Research is a team effort.</h3><p>From preparing the graph to validating route records, the work was built in stages and reviewed against a shared experimental protocol.</p></div>
          <div className="people-steps"><div><span>01</span><strong>Build the road model</strong><small>Represent Hanoi roads as a directed graph from a frozen OpenStreetMap snapshot.</small></div><div><span>02</span><strong>Set the conditions</strong><small>Prepare normal-speed, congestion and road-closure scenarios.</small></div><div><span>03</span><strong>Compare the methods</strong><small>Run five configurations on matched origin–destination pairs.</small></div><div><span>04</span><strong>Check the records</strong><small>Validate route edges, distance, ETA and oracle comparisons.</small></div></div>
        </div>
        <div className="team-credits"><span>THE RESEARCH TEAM</span><p>Trung Dương <i>·</i> Chu Thị Kim Xuyến <i>·</i> Phạm Thị Ngọc Minh</p><small>Faculty of Technology and Data Science · Foreign Trade University</small></div>
      </section>

      <section className="research-section sources-section" id="sources">
        <SectionHeading number="08" kicker="SOURCES & REPRODUCIBILITY" title="Open work. Traceable results." description="The website brings together results from separate project branches. Source code, benchmark records and validation reports remain available in the repository."/>
        <div className="sources-grid">
          <div><span>01 / PROJECT BRANCHES</span>{branches.map(b=><a key={b.name} href={b.url} target="_blank" rel="noreferrer">{b.name}<ArrowUpRight size={12}/></a>)}<a href={repository} target="_blank" rel="noreferrer">Main repository<ArrowUpRight size={12}/></a></div>
          <div><span>02 / RESEARCH RECORDS</span>{resources.map(r=><a key={r[0]} href={r[1]} target="_blank" rel="noreferrer"><span><strong>{r[0]}</strong><small>{r[2]}</small></span><ArrowUpRight size={12}/></a>)}</div>
          <div><span>03 / ACADEMIC REFERENCES</span>{refs.map(r=><div className="reference-entry" key={r[0]}><strong>{r[0]}</strong><p>{r[1]}</p>{r[2]?<a href={r[2]} target="_blank" rel="noreferrer">Read DOI <ArrowUpRight size={11}/></a>:<small>Background reference</small>}</div>)}</div>
        </div>
        <div className="repro-line"><span>GRAPH SHA-256</span><code>{graph.sha}</code><a href={repository+"/tree/feature/D06-summary/docs/d06"} target="_blank" rel="noreferrer">OPEN D06 EVIDENCE <ArrowUpRight size={12}/></a></div>
        <p className="copyright-note">Road network and map tiles: © OpenStreetMap contributors · ODbL 1.0. Research conclusions remain limited to the stated graph, cases and simulated conditions.</p>
      </section>

      <footer className="site-footer"><a className="footer-brand" href="#overview"><span className="brand-symbol"><RouteIcon size={17}/></span><span>ROUTELAB<small>AMBULANCE ROUTE OPTIMIZATION · GROUP 09</small></span></a><p>COSE202 · Group 09 · Foreign Trade University<br/>Student research prototype — not an emergency dispatch service.</p><a href={repository} target="_blank" rel="noreferrer">SOURCE REPOSITORY <ArrowUpRight size={12}/></a></footer>
    </main>
  </div>;
}
export default App;
