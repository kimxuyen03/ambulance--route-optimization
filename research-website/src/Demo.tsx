import {useEffect,useState} from "react";
import {MapContainer,TileLayer,Marker,Polyline,useMap} from "react-leaflet";
import L from "leaflet";
import {
  Activity,AlertCircle,ArrowRight,CheckCircle2,Clock3,Compass,
  Gauge,MapPin,RefreshCw,Route,SlidersHorizontal,Sparkles,Zap
} from "lucide-react";

type P={lat:number;lng:number};
type C={
  case_id:string;
  hospital:{name:string;coords:[number,number]};
  emergency_target:{coords:[number,number]};
};
type S={id:string;label:string;route_case_id:string};

const base=(import.meta.env.VITE_API_BASE_URL||"").replace(/\/$/,"");
const icon=(txt:string,color:string)=>L.divIcon({
  className:"pin",
  html:`<span style="background:${color}">${txt}</span>`,
  iconSize:[32,32],
  iconAnchor:[16,16]
});

function Fit({points}:{points:[number,number][]}){
  const map=useMap();
  useEffect(()=>{
    if(points.length>1) map.fitBounds(points,{padding:[42,42]});
  },[map,points]);
  return null;
}

export default function Demo(){
  const [status,setStatus]=useState("checking");
  const [cases,setCases]=useState<C[]>([]);
  const [scenarios,setScenarios]=useState<S[]>([]);
  const [caseId,setCaseId]=useState("");
  const [scenario,setScenario]=useState("");
  const [algorithm,setAlgorithm]=useState("astar");
  const [objective,setObjective]=useState("time");
  const [speed,setSpeed]=useState(40);
  const [start,setStart]=useState<P>({lat:21.0126,lng:105.8678});
  const [goal,setGoal]=useState<P>({lat:21.0058,lng:105.8501});
  const [route,setRoute]=useState<any>(null);
  const [message,setMessage]=useState("Checking existing API…");
  const [busy,setBusy]=useState(false);
  const [checking,setChecking]=useState(false);

  async function connect(){
    if(checking) return;
    setChecking(true);
    setStatus("checking");
    setMessage("Checking backend and preparing the road graph…");
    try{
      let ready=false;
      for(let attempt=0;attempt<40;attempt++){
        const st=await fetch(base+"/api/network/status",{cache:"no-store"});
        if(st.status>=500){
          setMessage("Backend is waking up. Retrying automatically…");
          await new Promise(resolve=>setTimeout(resolve,3000));
          continue;
        }
        if(!st.ok) throw Error("API HTTP "+st.status);
        const state=await st.json();
        if(state.status==="ready"){ready=true;break;}
        if(state.status==="error"){
          setStatus("unavailable");
          setMessage("Backend cannot prepare the road graph. Check the service logs.");
          return;
        }
        setStatus("loading");
        setMessage("Road graph is loading. Checking again automatically…");
        await new Promise(resolve=>setTimeout(resolve,3000));
      }
      if(!ready){
        setStatus("loading");
        setMessage("Road graph is taking longer than expected. Click Check connection to retry.");
        return;
      }
      const [a,b]=await Promise.all([
        fetch(base+"/api/test-cases"),
        fetch(base+"/api/traffic-scenarios")
      ]);
      if(!a.ok||!b.ok) throw Error("Could not load API scenarios");
      const ca=(await a.json()).cases||[];
      const sc=await b.json();
      setCases(ca);
      setScenarios(sc);
      if(ca[0]){
        setCaseId(ca[0].case_id);
        setStart({lat:ca[0].emergency_target.coords[0],lng:ca[0].emergency_target.coords[1]});
        setGoal({lat:ca[0].hospital.coords[0],lng:ca[0].hospital.coords[1]});
      }
      setStatus("ready");
      setMessage("API connected. Select a test case or drag the map markers.");
    }catch(e){
      setStatus("unavailable");
      setMessage(e instanceof Error?e.message:"API unavailable");
    }finally{
      setChecking(false);
    }
  }

  useEffect(()=>{void connect()},[]);

  function chooseCase(id:string){
    const selectedCase=cases.find(item=>item.case_id===id);
    setCaseId(id);
    setScenario("");
    setRoute(null);
    if(selectedCase){
      setStart({
        lat:selectedCase.emergency_target.coords[0],
        lng:selectedCase.emergency_target.coords[1]
      });
      setGoal({
        lat:selectedCase.hospital.coords[0],
        lng:selectedCase.hospital.coords[1]
      });
    }
  }

  async function run(){
    if(!Number.isFinite(speed)||speed<=0){
      setMessage("Speed must be greater than zero.");
      return;
    }
    setBusy(true);
    setRoute(null);
    try{
      const response=await fetch(base+"/api/route",{
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({
          start,
          goal,
          algorithm,
          speed_kmh:speed,
          traffic_scenario_id:scenario||null,
          objective
        })
      });
      const data=await response.json();
      if(!response.ok){
        throw Error(Array.isArray(data.detail)
          ?data.detail.map((item:any)=>item.msg).join("; ")
          :data.detail||"Route request failed");
      }
      setRoute(data);
      setMessage("Route calculated by the connected FastAPI service.");
    }catch(e){
      setMessage(e instanceof Error?e.message:"Route calculation failed");
    }finally{
      setBusy(false);
    }
  }

  const selectedCase=cases.find(item=>item.case_id===caseId);
  const availableScenarios=scenarios.filter(item=>!selectedCase||item.route_case_id===caseId);
  const points:[number,number][]=route?.coordinates||[];
  const routeReady=Boolean(route);
  const statusLabel=status==="ready"
    ?"API CONNECTED"
    :status==="checking"?"CONNECTING"
    :status==="loading"?"LOADING ROAD GRAPH"
    :"API UNAVAILABLE";

  return <div className="demo-box">
    <div className="simulation-toolbar">
      <div className="simulation-api-state">
        <span className={"dot "+status}/>
        <div>
          <strong>BACKEND STATUS</strong>
          <b>{statusLabel}</b>
        </div>
      </div>
      <p className="simulation-status-message" aria-live="polite">{message}</p>
      <button className="simulation-refresh" onClick={()=>void connect()} disabled={checking}>
        <RefreshCw size={15} className={checking?"is-spinning":""}/>
        {checking?"Checking…":"Check connection"}
      </button>
    </div>

    <div className="simulation-workspace">
      <section className="simulation-map-column">
        <div className="simulation-map-card">
          <div className="simulation-panel-heading">
            <div>
              <span className="simulation-step">01 / NETWORK VIEW</span>
              <h3>Hanoi road network</h3>
              <p>Map canvas · move the markers to change the endpoints</p>
            </div>
            <div className="simulation-map-tag"><MapPin size={14}/> {selectedCase?.case_id||"CUSTOM ROUTE"}</div>
          </div>

          <div className="simulation-map-frame">
            <MapContainer center={[21.025,105.85]} zoom={13} className="map">
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              <Marker
                position={[start.lat,start.lng]}
                icon={icon("A","#147f78")}
                draggable={status==="ready"}
                eventHandlers={{
                  dragend:event=>{
                    const point=event.target.getLatLng();
                    setStart({lat:point.lat,lng:point.lng});
                    setRoute(null);
                  }
                }}
              />
              <Marker
                position={[goal.lat,goal.lng]}
                icon={icon("H","#ca7657")}
                draggable={status==="ready"}
                eventHandlers={{
                  dragend:event=>{
                    const point=event.target.getLatLng();
                    setGoal({lat:point.lat,lng:point.lng});
                    setRoute(null);
                  }
                }}
              />
              {route&&<Polyline positions={points} pathOptions={{color:"#28a9c4",weight:6,opacity:.95}}/>}
              {route?.traffic_event_edge_coordinates?.map((edge:number[][],index:number)=>(
                <Polyline
                  key={index}
                  positions={edge as [number,number][]}
                  pathOptions={{color:"#dd785d",weight:5,dashArray:"7 7"}}
                />
              ))}
              {route&&<Fit points={points}/>}
            </MapContainer>
            <div className="simulation-map-overlay">
              <span><i className="legend-start"/> A · Emergency origin</span>
              <span><i className="legend-hospital"/> H · Hospital</span>
              <span><i className="legend-route"/> Calculated route</span>
              {Boolean(route?.traffic_event_edge_coordinates?.length)&&
                <span><i className="legend-event"/> Traffic event</span>}
            </div>
          </div>

          <div className="simulation-map-caption">
            <span><Compass size={14}/> ROUTE GEOMETRY / OPENSTREETMAP</span>
            <span>Drag A or H to edit endpoints</span>
          </div>
        </div>

        <div className="simulation-output-card">
          <div className="simulation-output-heading">
            <div>
              <span className="simulation-step">02 / COMPUTED OUTPUT</span>
              <h3>Route analysis</h3>
            </div>
            {routeReady
              ?<span className="simulation-result-state"><CheckCircle2 size={14}/> RESULT READY</span>
              :<span className="simulation-result-state is-pending"><Activity size={14}/> AWAITING RUN</span>}
          </div>
          {routeReady
            ?<div className="simulation-result-grid">
              <article>
                <span><Route size={14}/> TOTAL DISTANCE</span>
                <strong>{route.distance_km.toFixed(3)} <small>km</small></strong>
              </article>
              <article>
                <span><Clock3 size={14}/> ESTIMATED TRAVEL TIME</span>
                <strong>{(route.estimated_time_sec/60).toFixed(2)} <small>min</small></strong>
              </article>
              <article>
                <span><Gauge size={14}/> SEARCH CONFIGURATION</span>
                <strong className="result-text">{route.algorithm.toUpperCase()}</strong>
                <small>{route.objective==="time"?"Minimize ETA":"Minimize distance"}</small>
              </article>
            </div>
            :<div className="simulation-empty-result">
              <div className="empty-result-icon"><Activity size={19}/></div>
              <div>
                <strong>No route has been calculated yet</strong>
                <p>Choose the test conditions, then run the experiment to populate distance, ETA and route details here.</p>
              </div>
            </div>}
          {route?.traffic_note&&<p className="simulation-traffic-note"><Zap size={14}/>{route.traffic_note}</p>}
        </div>
      </section>

      <aside className="simulation-controls">
        <div className="simulation-controls-heading">
          <span className="simulation-step">EXPERIMENT SETUP</span>
          <div><SlidersHorizontal size={18}/><h3>Route parameters</h3></div>
          <p>Use the same endpoints when comparing algorithms or traffic conditions.</p>
        </div>

        <div className="simulation-control-section">
          <span className="simulation-control-number">01</span>
          <div className="simulation-control-body">
            <h4>Test scenario</h4>
            <label htmlFor="simulation-case">Hospital case</label>
            <select id="simulation-case" value={caseId} onChange={event=>chooseCase(event.target.value)} disabled={status!=="ready"}>
              {cases.length
                ?cases.map(item=><option key={item.case_id} value={item.case_id}>{item.case_id} · {item.hospital.name}</option>)
                :<option value="">Connect backend first</option>}
            </select>
            <label htmlFor="simulation-traffic">Traffic condition</label>
            <select id="simulation-traffic" value={scenario} onChange={event=>{setScenario(event.target.value);setRoute(null)}} disabled={status!=="ready"}>
              <option value="">Baseline · no event</option>
              {availableScenarios.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}
            </select>
          </div>
        </div>

        <div className="simulation-control-section">
          <span className="simulation-control-number">02</span>
          <div className="simulation-control-body">
            <h4>Search configuration</h4>
            <label htmlFor="simulation-algorithm">Algorithm</label>
            <select id="simulation-algorithm" value={algorithm} onChange={event=>{setAlgorithm(event.target.value);setRoute(null)}} disabled={status!=="ready"}>
              <option value="astar">A* Search</option>
              <option value="dijkstra">Dijkstra</option>
            </select>
            <label htmlFor="simulation-objective">Optimization objective</label>
            <select id="simulation-objective" value={objective} onChange={event=>{setObjective(event.target.value);setRoute(null)}} disabled={status!=="ready"}>
              <option value="time">Minimize estimated travel time</option>
              <option value="distance">Minimize route distance</option>
            </select>
          </div>
        </div>

        <div className="simulation-control-section">
          <span className="simulation-control-number">03</span>
          <div className="simulation-control-body">
            <h4>Travel assumptions</h4>
            <label htmlFor="simulation-speed">Assumed ambulance speed</label>
            <div className="simulation-speed-input">
              <input
                id="simulation-speed"
                type="number"
                min="1"
                step="1"
                value={speed}
                onChange={event=>{setSpeed(Number(event.target.value));setRoute(null)}}
                disabled={status!=="ready"}
              />
              <span>km/h</span>
            </div>
            <p className="simulation-field-help">This is a model input, not a measured real-time speed.</p>
          </div>
        </div>

        <div className="simulation-control-footer">
          <button className="simulation-run-button" disabled={status!=="ready"||busy} onClick={()=>void run()}>
            {busy?<RefreshCw size={17} className="is-spinning"/>:<PlayIcon/>}
            {busy?"Calculating route…":"Run route simulation"}
            {!busy&&<ArrowRight size={16}/>}
          </button>
          <div className="simulation-drag-note"><MapPin size={14}/> You can also drag the A and H markers on the map.</div>
        </div>

        <div className="simulation-method-note">
          <Sparkles size={15}/>
          <p><strong>Comparison protocol</strong> Keep the same origin and destination, then change one parameter at a time to observe its effect.</p>
        </div>
      </aside>
    </div>

    <div className="simulation-disclaimer">
      <AlertCircle size={15}/>
      <p>Research prototype. Travel speeds are assumed and traffic events are simulated. Results are not live traffic estimates or ambulance dispatch instructions.</p>
    </div>
  </div>;
}

function PlayIcon(){
  return <span className="simulation-play-glyph">▶</span>;
}
