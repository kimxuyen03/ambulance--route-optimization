export const repo="https://github.com/kimxuyen03/ambulance--route-optimization";
export const graph={id:"hanoi-road-snapshot-candidate-v1",nodes:37941,roads:40901,arcs:74866,sha:"7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0",status:"Approved for D05 benchmark use"};
export const benchmark={runs:1350,reachable:1305,noRoute:45,errors:0,teamReview:"Pending team review",branch:"feature/D06-summary",commit:"4e85d8f350d3bb8b5144c62a60a641d69506ec92"};
export const algorithms=[
{label:"Dijkstra",median:59.31,p95:145.61,exp:16782.32,eta:398.10,gap:0,matches:"261/261"},
{label:"A*",median:140.69,p95:249.65,exp:4396.52,eta:398.10,gap:0,matches:"261/261"},
{label:"WA* · 1.5",median:129.48,p95:215.64,exp:1387.46,eta:405.30,gap:2.03,matches:"45/261"},
{label:"WA* · 2.0",median:126.21,p95:201.43,exp:740.50,eta:415.25,gap:6.55,matches:"36/261"},
{label:"A*-ML",median:2227.70,p95:7643.36,exp:2887.99,eta:438.91,gap:4.96,matches:"57/261"}];
export const rq2=[
{scenario:"Normal",n:30,reachable:30,unreachable:0,improved:0,saved:0,extra:0,rate:0},
{scenario:"Congestion",n:30,reachable:30,unreachable:0,improved:28,saved:17.09,extra:0.0415,rate:93.33},
{scenario:"Closure",n:30,reachable:27,unreachable:3,improved:0,saved:0,extra:0,rate:0}];
export const ml={samples:87,mae:46.28,rmse:60.46,over:80.46,overCount:70,geoMae:109.66,inference:1.191,share:91.98};
export const branches=["feature/A02-baseline-pilot","feature/A03-temporal-data-pipeline","feature/A04-route-validation","feature/D05-main-benchmark","feature/D06-summary"].map(b=>({name:b,url:repo+"/tree/"+b}));
export const resources=[
["D06 research summary",repo+"/blob/feature/D06-summary/docs/d06/README.md","Methods, denominators, main findings and limitations."],
["Main algorithm summary CSV",repo+"/blob/feature/D06-summary/docs/d06/main_algorithm_summary.csv","Five algorithm configurations, overall summary."],
["Scenario summary CSV",repo+"/blob/feature/D06-summary/docs/d06/main_scenario_summary.csv","Per-scenario measurements."],
["RQ2 paired results",repo+"/blob/feature/D06-summary/docs/d06/rq2_summary.csv","Distance-optimal vs time-optimal comparisons."],
["D06 final validation",repo+"/blob/feature/D06-summary/docs/d06/d06_final_validation.json","Technical validation record and source checksums."],
["A04 independent validation",repo+"/blob/feature/A04-route-validation/docs/a04/A04_ROUTE_VALIDATION_REPORT.md","Independent route-record verification."],
["Existing API contract",repo+"/blob/main/docs/INTERFACE.md","Actual supported request and response schema."]
];
export const refs=[
["Dijkstra (1959)","A note on two problems in connexion with graphs","https://doi.org/10.1007/BF01386390"],
["Hart, Nilsson & Raphael (1968)","A Formal Basis for the Heuristic Determination of Minimum Cost Paths","https://doi.org/10.1109/TSSC.1968.300136"],
["Pohl (1970)","Heuristic search viewed as path finding in a graph","https://doi.org/10.1016/0004-3702(70)90007-X"],
["Likhachev et al. (2003)","ARA*: Anytime A* with provable bounds on sub-optimality",""]
];