import {useState} from "react";
import {MapContainer,TileLayer,CircleMarker} from "react-leaflet";
import Demo from "./Demo";
import {algorithms,branches,graph,ml,refs,repo,resources,rq2} from "./data";

const nav=[["The question","question"],["Method","method"],["Algorithms","algorithms"],["Results","results"],["Try the demo","demo"],["The team","team"],["Sources","sources"]];

const algorithmNotes:Record<string,{formula:string;detail:string;note:string}>={
  "Dijkstra":{formula:"f(n) = g(n)",detail:"Expands the node with the lowest accumulated cost. We use it as the same-scenario reference for the optimal travel-time route.",note:"No heuristic · Optimal with non-negative costs"},
  "A*":{formula:"f(n) = g(n) + h(n)",detail:"Adds a lower-bound estimate of the remaining travel time. In this study, the heuristic uses a conservatively scaled Haversine estimate.",note:"Geographic lower-bound heuristic"},
  "WA* · 1.5":{formula:"f(n) = g(n) + 1.5h(n)",detail:"Gives the heuristic more influence than standard A*. This can reduce search effort, but may move the result away from the optimal route.",note:"Weighted search · Empirical route gap"},
  "WA* · 2.0":{formula:"f(n) = g(n) + 2.0h(n)",detail:"Uses a stronger heuristic weight. It explored fewer nodes in this benchmark, with a larger measured route-quality trade-off.",note:"Weighted search · No formal bound claimed"},
  "A*-ML":{formula:"f(n) = g(n) + hML(n)",detail:"Uses a learned estimate of the remaining travel time. Model prediction and inference overhead are evaluated separately.",note:"Approximate heuristic · No optimality guarantee"}
};

function SectionHead({number,title,description}:{number:string;title:string;description:string}){
  return <div className="section-head"><span className="section-number">{number}</span><div><h2>{title}</h2><p>{description}</p></div></div>;
}

function HanoiMap(){
  return <figure className="hero-map-card">
    <div className="map-card-top"><span>Hà Nội · Viet Nam</span><span>Map data: OpenStreetMap</span></div>
    <div className="hero-map-wrap">
      <MapContainer center={[21.0285,105.8542]} zoom={12} scrollWheelZoom={false} className="hero-map">
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>
        <CircleMarker center={[21.0285,105.8542]} radius={6} pathOptions={{color:"#fff",weight:2,fillColor:"#a64c31",fillOpacity:1}}/>
      </MapContainer>
    </div>
    <figcaption><span>{graph.nodes.toLocaleString()} nodes in the research graph</span><span>This map shows the study area, not a calculated route.</span></figcaption>
  </figure>;
}

function App(){
  const [menuOpen,setMenuOpen]=useState(false);
  return <div className="site">
    <div className="topline"><span>COSE202 / GROUP 09</span><span>FOREIGN TRADE UNIVERSITY · HANOI</span></div>
    <header className="site-header">
      <a className="wordmark" href="#top">RouteLab<span> / research notes</span></a>
      <button className="menu-button" onClick={()=>setMenuOpen(!menuOpen)} aria-label="Open navigation">{menuOpen?"Close":"Menu"}</button>
      <nav className={menuOpen?"nav-open":""}>{nav.map(([label,id])=><a key={id} href={"#"+id} onClick={()=>setMenuOpen(false)}>{label}</a>)}</nav>
      <a className="source-link" href={repo} target="_blank" rel="noreferrer">GitHub ↗</a>
    </header>

    <main id="top">
      <section className="cover" id="question">
        <div className="cover-copy">
          <p className="eyebrow">A STUDENT RESEARCH PROJECT · DECEMBER 2026</p>
          <h1>Can a longer road get an ambulance there sooner?</h1>
          <p className="cover-deck">We tested how route choice changes when Hanoi roads slow down or close — and whether the route with the shortest distance is still the quickest one.</p>
          <div className="byline">
            <span>Research by</span>
            <strong>Trung Dương · Chu Thị Kim Xuyến · Phạm Thị Ngọc Minh</strong>
            <small>Faculty of Technology and Data Science, Foreign Trade University</small>
          </div>
        </div>
        <HanoiMap/>
        <div className="cover-caption"><span>01 / THE STUDY</span><span>Route optimization under simulated traffic</span></div>
      </section>

      <section className="at-a-glance" aria-label="Study at a glance">
        <div className="glance-label">At a glance</div>
        <div><strong>30</strong><span>origin–destination pairs</span></div>
        <div><strong>5</strong><span>algorithm configurations</span></div>
        <div><strong>3</strong><span>traffic scenarios</span></div>
        <div><strong>1,350</strong><span>benchmark runs</span></div>
      </section>

      <section className="article-section" id="background">
        <SectionHead number="01" title="Why distance is not the whole story" description="A short route can take longer when one of its roads is congested. We wanted to measure how much that difference matters in a controlled road network."/>
        <div className="article-columns">
          <div className="body-copy">
            <p>We represented Hanoi roads as connected, one-way and two-way road segments. Each segment has a distance and an assumed travel speed. For the experiment, we changed selected speeds or closed selected roads, then calculated routes under the same conditions.</p>
            <p>The comparison has two parts. First, we measured how much work each search algorithm needed to find a route. Then we compared routes that minimize distance with routes that minimize estimated travel time.</p>
          </div>
          <div className="questions">
            <div><span>RQ1</span><p>How do Dijkstra, A* and Weighted A* compare in runtime, node expansions and route quality under simulated traffic?</p></div>
            <div><span>RQ2</span><p>When traffic is congested, what changes when the route is chosen by estimated travel time instead of distance?</p></div>
          </div>
        </div>
      </section>

      <section className="article-section pale-section" id="method">
        <SectionHead number="02" title="How we ran the experiment" description="The same road graph, test trips and traffic events were used for every algorithm. That lets us compare their results on equal terms."/>
        <ol className="method-steps">
          <li><span>01</span><div><strong>Build the road network</strong><p>Use a frozen OpenStreetMap snapshot and represent road segments as directed edges.</p></div></li>
          <li><span>02</span><div><strong>Assign travel-time costs</strong><p>Convert each edge's distance and assumed speed into a cost measured in seconds.</p></div></li>
          <li><span>03</span><div><strong>Apply traffic events</strong><p>Run normal-speed, congestion and road-closure scenarios.</p></div></li>
          <li><span>04</span><div><strong>Run the search methods</strong><p>Test five configurations on the same origin–destination pairs.</p></div></li>
          <li><span>05</span><div><strong>Compare the outcomes</strong><p>Record runtime, node expansions, estimated travel time, distance and route gap.</p></div></li>
          <li><span>06</span><div><strong>Validate the route records</strong><p>Check directed edges, closures, distance, ETA and comparisons with a Dijkstra reference.</p></div></li>
        </ol>
        <div className="technical-notes">
          <div><span className="small-label">ROAD NETWORK</span><strong>G = (V, E)</strong><p>V is the set of road nodes; E is the set of directed road segments. Closed edges are excluded in the relevant scenario.</p></div>
          <div><span className="small-label">TRAVEL-TIME COST</span><strong>c(e) = 3600 × d(e) / v(e)</strong><p>Distance d is measured in kilometres, speed v in km/h and edge cost c in seconds.</p></div>
          <div><span className="small-label">SCENARIO ASSUMPTIONS</span><strong>40 / 12 km/h</strong><p>Normal and congestion speeds respectively; closure tests use two candidate roads. These are assumptions, not live traffic readings.</p></div>
        </div>
        <div className="graph-record">
          <div><span className="small-label">FROZEN GRAPH SNAPSHOT</span><strong>{graph.id}</strong></div>
          <div><span className="small-label">NODES</span><strong>{graph.nodes.toLocaleString()}</strong></div>
          <div><span className="small-label">ROAD RECORDS</span><strong>{graph.roads.toLocaleString()}</strong></div>
          <div><span className="small-label">DIRECTED ARCS</span><strong>{graph.arcs.toLocaleString()}</strong></div>
          <p>SHA-256: <code>{graph.sha}</code>. This snapshot is approved for the D05 research benchmark, not operational deployment. Map data © OpenStreetMap contributors, ODbL 1.0.</p>
        </div>
      </section>

      <section className="article-section" id="algorithms">
        <SectionHead number="03" title="The search methods" description="We compared five configurations. The main difference is how much each method relies on the cost already travelled versus its estimate of the remaining route."/>
        <div className="algorithm-list">
          {algorithms.map((item,index)=>{
            const note=algorithmNotes[item.label];
            return <article className="algorithm-row" key={item.label}>
              <span className="algorithm-index">0{index+1}</span>
              <div className="algorithm-name"><h3>{item.label}</h3><small>{note.note}</small></div>
              <div className="algorithm-description"><strong>{note.formula}</strong><p>{note.detail}</p></div>
            </article>;
          })}
        </div>
      </section>

      <section className="article-section pale-section" id="experiments">
        <SectionHead number="04" title="The test set" description="Every configuration was evaluated on the same 30 trips, across three traffic scenarios, with three repeated runs."/>
        <div className="test-layout">
          <div className="test-total"><strong>1,350</strong><span>main benchmark runs</span><p>30 trips × 3 scenarios × 3 repeats × 5 configurations</p></div>
          <div className="test-breakdown">
            <div><strong>30</strong><span>OD pairs</span><small>10 representative pairs per hospital</small></div>
            <div><strong>3</strong><span>traffic scenarios</span><small>Normal · Congestion · Closure</small></div>
            <div><strong>3</strong><span>repeats</span><small>For each algorithm and scenario</small></div>
            <div><strong>5</strong><span>configurations</span><small>Dijkstra, A*, WA* 1.5, WA* 2.0, A*-ML</small></div>
          </div>
        </div>
        <p className="method-footnote">Runtime and expansion summaries include no-route runs. ETA and route-gap summaries use reachable runs only. P95 uses the nearest-rank method.</p>
      </section>

      <section className="article-section" id="results">
        <SectionHead number="05" title="What the benchmark showed" description="The figures below come from the frozen research benchmark. They describe the behaviour of these methods on this graph and test set, not real ambulance arrival times."/>
        <div className="review-line"><span>VALIDATION STATUS</span><strong>Technical checks passed · Team review pending</strong><small>D06 technical validation was recorded on 21 December 2026. Final group review is still pending.</small></div>
        <div className="result-counts">
          <div><strong>1,350</strong><span>completed runs</span></div>
          <div><strong>1,305</strong><span>reachable runs</span></div>
          <div><strong>45</strong><span>no-route runs</span></div>
          <div><strong>0</strong><span>error runs</span></div>
        </div>
        <div className="chart-pair">
          <div className="chart-block">
            <h3>Median query runtime</h3><p className="chart-unit">Milliseconds · lower is faster</p>
            {algorithms.map(a=><div className="result-bar" key={a.label}><div><span>{a.label}</span><strong>{a.median.toLocaleString("en-US",{maximumFractionDigits:1})} ms</strong></div><i><b style={{width:Math.max(1,a.median/2300*100)+"%"}}/></i></div>)}
            <small>Query time includes query preparation and search. It is not ambulance travel time.</small>
          </div>
          <div className="chart-block">
            <h3>Mean node expansions</h3><p className="chart-unit">Number of expanded nodes · lower means less search effort</p>
            {algorithms.map(a=><div className="result-bar" key={a.label}><div><span>{a.label}</span><strong>{Math.round(a.exp).toLocaleString()}</strong></div><i><b style={{width:Math.max(1,a.exp/18000*100)+"%"}}/></i></div>)}
            <small>Includes completed no-route runs. Fewer expansions do not always mean lower runtime.</small>
          </div>
        </div>
        <div className="table-wrap">
          <div className="table-caption"><strong>Full configuration summary</strong><span>n = 270 per configuration for runtime and expansions</span></div>
          <div className="table-scroll"><table><thead><tr><th>Method</th><th>Median</th><th>P95</th><th>Mean expansions</th><th>Median ETA</th><th>Mean gap</th><th>Oracle matches</th></tr></thead><tbody>{algorithms.map(a=><tr key={a.label}><th>{a.label}</th><td>{a.median.toFixed(2)} ms</td><td>{a.p95.toFixed(2)} ms</td><td>{Math.round(a.exp).toLocaleString()}</td><td>{a.eta.toFixed(2)} s</td><td>{a.gap.toFixed(2)}%</td><td>{a.matches}</td></tr>)}</tbody></table></div>
          <p>ETA and route gap use 261 reachable runs per configuration. The oracle is same-scenario time-optimal Dijkstra.</p>
        </div>
        <div className="interpretations">
          <article><span>01 / CLASSICAL SEARCH</span><h3>A* searched less, but took longer.</h3><p>A* reduced mean node expansions by about 73.8% compared with Dijkstra and matched the oracle on all reachable runs. Its median query runtime was higher in the recorded environment.</p></article>
          <article><span>02 / WEIGHTED SEARCH</span><h3>Fewer expansions came with a route-quality trade-off.</h3><p>WA* 2.0 had the fewest mean expansions (about 741), but its mean empirical route gap was 6.55%. This is not a formal suboptimality bound.</p></article>
          <article><span>03 / MACHINE-LEARNING HEURISTIC</span><h3>Inference cost outweighed the reduction in search.</h3><p>A*-ML used about 34.3% fewer mean expansions than A*, but its median query runtime was about 15.8 times higher. Model inference represented about 92.0% of query time.</p></article>
        </div>
        <div className="rq2-study">
          <div className="rq2-lead"><span className="small-label">A SEPARATE PAIRED EXPERIMENT · RQ2</span><strong>28 / 30</strong><h3>Congested trips with a lower estimated travel time</h3><p>For 28 of 30 congestion pairs, the time-optimised route improved ETA. It was, on average, slightly longer than the distance-optimised route.</p></div>
          <div className="rq2-data">
            <div><span>Mean ETA saved</span><strong>17.09 s</strong></div>
            <div><span>Mean extra distance</span><strong>0.0415 km</strong></div>
            <div><span>Relative ETA saving</span><strong>4.84%</strong></div>
            <div><span>Relative distance increase</span><strong>1.12%</strong></div>
            {rq2.map(row=><div className="scenario-line" key={row.scenario}><span>{row.scenario}<small>{row.reachable}/{row.n} reachable</small></span><i><b style={{width:row.rate+"%"}}/></i><strong>{row.improved}/{row.reachable}</strong></div>)}
            <p>In the closure scenario, 3 pairs had no route. Under the configured assumptions, the normal and closure comparisons showed no objective-driven ETA improvement.</p>
          </div>
        </div>
        <div className="ml-record">
          <div><span className="small-label">A*-ML DIAGNOSTICS · 87 UNIQUE REACHABLE SAMPLES</span><h3>Prediction accuracy alone does not make a safe heuristic.</h3><p>The learned estimate had a lower prediction error than the geographic baseline, but it still overestimated the remaining travel time in many cases. It has no admissibility or optimality guarantee.</p></div>
          <div className="ml-values"><div><span>ML heuristic MAE</span><strong>{ml.mae} s</strong><small>Geographic baseline: {ml.geoMae} s</small></div><div><span>Overestimation rate</span><strong>{ml.over}%</strong><small>{ml.overCount} of 87 samples</small></div><div><span>Mean inference time</span><strong>{ml.inference} ms</strong><small>609,471 predictions</small></div><div><span>Inference share</span><strong>{ml.share}%</strong><small>Of total query time</small></div></div>
          <p className="method-footnote">There was no matched cache-disabled ML control. The ML version is an approximate research extension.</p>
        </div>
        <div className="validation-record">
          <div><span className="small-label">A04 · INDEPENDENT ROUTE VALIDATION</span><h3>1,350 route records checked independently</h3><p>A04 checked provenance, directed edges, closures, distances, ETA, no-route handling and Dijkstra oracle comparisons.</p></div>
          <div><strong>1,350 / 1,350 <small>route records</small></strong><strong>7 / 7 <small>output checksums</small></strong><strong>90 / 90 <small>oracle pairs</small></strong><strong>0 <small>validation issues</small></strong></div>
          <a href={repo+"/blob/feature/A04-route-validation/docs/a04/A04_ROUTE_VALIDATION_REPORT.md"} target="_blank" rel="noreferrer">Read the A04 validation report ↗</a>
        </div>
      </section>

      <section className="article-section demo-area" id="demo">
        <SectionHead number="06" title="Try the route demo" description="Choose a hospital case, select A* or Dijkstra, and apply a simulated traffic event. The map will show the route returned by the project API."/>
        <p className="demo-caveat">The demo depends on the connected FastAPI service. It uses assumed speeds and simulated traffic; it is not a live dispatch or traffic service.</p>
        <Demo/>
      </section>

      <section className="article-section pale-section" id="limitations">
        <SectionHead number="07" title="What this experiment cannot tell us" description="The results should be read within the limits of the graph, sample and assumptions used here."/>
        <div className="limits-columns">
          <div><h3>Current limits</h3><ul><li>Traffic uses assumed speeds and seeded closures; no live or predictive traffic data.</li><li>The frozen OSM graph is approved for the D05 benchmark, not real-world operation.</li><li>Turn restrictions, ambulance access, hospital eligibility and capacity are not fully modeled.</li><li>Snapping uncertainty remains; TC03 start snapping was reported at roughly 385 m in an integration record.</li><li>The hospital holdout had historical exposure in earlier A03 evaluations; it is not a pristine unseen test set.</li><li>A*-ML overestimated on 80.46% of 87 prediction samples and has no admissibility guarantee.</li></ul></div>
          <div><h3>What to test next</h3><ul><li>Evaluate dynamic rerouting with measured traffic data.</li><li>Improve road-access, turn-restriction and hospital-entry modeling.</li><li>Reduce ML inference overhead and investigate stronger heuristic guarantees.</li><li>Evaluate time-budgeted ARA* only after validated implementation.</li><li>Expand geographic and scenario coverage before considering operational use.</li></ul></div>
        </div>
        <p className="scope-note">Scope: these results describe modeled routes and computational performance. They do not establish actual ambulance arrival times, clinical outcomes or deployment readiness.</p>
      </section>

      <section className="article-section team-area" id="team">
        <SectionHead number="08" title="Who worked on it" description="RouteLab is a COSE202 Group 9 student project at Foreign Trade University. The work combines road-network modeling, search algorithms and controlled experiments."/>
        <div className="team-journal">
          <div><span>01</span><strong>Build the road model</strong><p>Represent Hanoi roads as a directed graph from a frozen OpenStreetMap snapshot.</p></div>
          <div><span>02</span><strong>Set the conditions</strong><p>Prepare normal-speed, congestion and road-closure scenarios.</p></div>
          <div><span>03</span><strong>Compare the methods</strong><p>Run five configurations on matched origin–destination pairs.</p></div>
          <div><span>04</span><strong>Check the records</strong><p>Validate route edges, distance, ETA and oracle comparisons.</p></div>
        </div>
        <div className="contributors"><span className="small-label">THE RESEARCH TEAM</span><p>Trung Dương <span>·</span> Chu Thị Kim Xuyến <span>·</span> Phạm Thị Ngọc Minh</p><small>Faculty of Technology and Data Science · Foreign Trade University</small></div>
        <p className="scope-note">The prototype compares routes under modeled conditions. It cannot report live traffic, confirm ambulance access to every road, or predict real emergency arrival times.</p>
      </section>

      <section className="article-section" id="sources">
        <SectionHead number="09" title="Sources and reproducibility" description="The website brings together results from separate project branches. The source code, benchmark records and validation reports remain available in the repository."/>
        <div className="source-columns">
          <div><h3>Project branches</h3>{branches.map(b=><a key={b.name} href={b.url} target="_blank" rel="noreferrer">{b.name} ↗</a>)}<a href={repo} target="_blank" rel="noreferrer">Main repository ↗</a></div>
          <div><h3>Research records</h3>{resources.map(r=><a key={r[0]} href={r[1]} target="_blank" rel="noreferrer"><strong>{r[0]}</strong><small>{r[2]}</small></a>)}</div>
          <div><h3>Academic references</h3>{refs.map(r=><div className="reference-item" key={r[0]}><strong>{r[0]}</strong><span>{r[1]}</span>{r[2]?<a href={r[2]} target="_blank" rel="noreferrer">DOI ↗</a>:<small>Background reference; no DOI link listed.</small>}</div>)}</div>
        </div>
        <div className="repro-line"><span>Graph SHA-256</span><code>{graph.sha}</code><a href={repo+"/tree/feature/D06-summary/docs/d06"} target="_blank" rel="noreferrer">Open D06 evidence ↗</a></div>
        <p className="copyright-note">Road network and map tiles: © OpenStreetMap contributors · ODbL 1.0. Research conclusions remain limited to the stated graph, cases and simulated conditions.</p>
      </section>
    </main>
    <footer className="site-footer"><a className="wordmark" href="#top">RouteLab<span> / COSE202 Group 09</span></a><span>Student research prototype · Not an emergency dispatch service.</span><a href={repo} target="_blank" rel="noreferrer">Repository ↗</a></footer>
  </div>;
}
export default App;
