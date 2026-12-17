
import {useEffect,useMemo,useState} from 'react';
import {Area,AreaChart,Bar,BarChart,CartesianGrid,Cell,Line,LineChart,ResponsiveContainer,Tooltip,XAxis,YAxis} from 'recharts';
import {Activity,AlertTriangle,BarChart3,Bot,Database,Download,LayoutDashboard,MessageCircle,RefreshCw,ShieldCheck,TrendingDown,TrendingUp} from 'lucide-react';

const API=import.meta.env.VITE_API_URL||'http://localhost:8000';

type AnyObj=Record<string,any>;

const n=(v:any)=>typeof v==='number'?new Intl.NumberFormat('es-CO',{maximumFractionDigits:0}).format(v):'—';

async function get(path:string){
 const r=await fetch(API+path);
 if(!r.ok)throw new Error('API '+r.status);
 return r.json();
}

export default function App(){
 const [summary,setSummary]=useState<AnyObj>({});
 const [quality,setQuality]=useState<AnyObj>({});
 const [series,setSeries]=useState<AnyObj[]>([]);
 const [daily,setDaily]=useState<AnyObj[]>([]);
 const [hourly,setHourly]=useState<AnyObj[]>([]);
 const [anomalies,setAnomalies]=useState<AnyObj[]>([]);
 const [incident,setIncident]=useState<AnyObj>({});
 const [resolution,setResolution]=useState('5min');
 const [start,setStart]=useState('2026-02-01');
 const [end,setEnd]=useState('2026-02-11');
 const [loading,setLoading]=useState(true);
 const [error,setError]=useState('');
 const [tab,setTab]=useState('Overview');
 const [messages,setMessages]=useState<AnyObj[]>([]);
 const [question,setQuestion]=useState('');
 const [chatBusy,setChatBusy]=useState(false);
 const [ai,setAi]=useState('');

 async function refresh(){
  setLoading(true);
  setError('');
  try{
   const q=`?start=${start}&end=${end}`;
   const [s,qu,ts,d,h,a,i,health]=await Promise.all([
    get('/api/summary'+q),
    get('/api/quality'),
    get(`/api/series${q}&resolution=${resolution}`),
    get('/api/daily'+q),
    get('/api/hourly'+q),
    get('/api/anomalies?limit=30'),
    get('/api/incident'),
    get('/api/health')
   ]);
   setSummary(s);
   setQuality(qu);
   setSeries(ts);
   setDaily(d);
   setHourly(h);
   setAnomalies(a);
   setIncident(i);
   setAi(health.ai_configured?'AI disponible':'Modo de respaldo');
  }catch(e:any){
   setError('No fue posible conectar con el backend. '+e.message);
  }finally{
   setLoading(false);
  }
 }

 useEffect(()=>{refresh()},[start,end,resolution]);

 const fmtTime=(v:string)=>v?.slice(5,16).replace('T',' ')||'';

 async function ask(text=question){
  if(!text.trim()||chatBusy)return;
  setMessages(m=>[...m,{role:'user',text}]);
  setQuestion('');
  setChatBusy(true);
  try{
   const r=await fetch(API+'/api/chat',{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({message:text,start,end})
   });
   const data=await r.json();
   setMessages(m=>[...m,{role:'assistant',text:data.answer,mode:data.mode,tool:data.tool}]);
  }catch{
   setMessages(m=>[...m,{
    role:'assistant',
    text:'No se pudo conectar con el servicio. El dashboard continúa disponible cuando el backend esté activo.',
    mode:'error'
   }]);
  }finally{
   setChatBusy(false);
  }
 }

 const nav=[
  ['Overview',LayoutDashboard],
  ['Availability Trends',Activity],
  ['Anomaly Detection',AlertTriangle],
  ['Data Quality',Database],
  ['AI Assistant',MessageCircle]
 ] as const;

 return <div className="shell">
  <aside className="sidebar">
   <div className="brand">
    <div className="brandmark">R</div>
    <div><b>RAPPI</b><small>STORE INTELLIGENCE</small></div>
   </div>

   <div className="workspace">
    <span className="dot"/> LIVE DATASET <span className="tag">2026</span>
   </div>

   <nav>
    {nav.map(([name,Icon])=>
     <button
      key={name}
      className={tab===name?'active':''}
      onClick={()=>{
       setTab(name);
       if(name==='AI Assistant'){
        document.getElementById('assistant')?.scrollIntoView({behavior:'smooth'});
       }
      }}
     >
      <Icon size={17}/>{name}
     </button>
    )}
   </nav>

   <div className="sidebottom">
    <div className="secure">
     <ShieldCheck size={17}/>
     <span>Python verified<br/><small>Deterministic analytics</small></span>
    </div>
    <small>ENGINEERING ANALYTICS · V1.0</small>
   </div>
  </aside>

  <main className="main">
   <header className="topbar">
    <div>
     <div className="eyebrow">OPERATIONS / ANALYTICS</div>
     <h1>Availability intelligence</h1>
     <p>Visibilidad histórica de tiendas agregadas · Colombia (UTC−5)</p>
    </div>
    <div className="top-actions">
     <span className="status"><i/> {ai||'Conectando'}</span>
     <button className="iconbtn" onClick={refresh}><RefreshCw size={16}/></button>
    </div>
   </header>

   {error&&<div className="error">{error}</div>}

   <section className="filters">
    <div className="filtertitle">PERÍODO ANALIZADO</div>
    <label>Desde<input type="date" value={start} onChange={e=>setStart(e.target.value)}/></label>
    <label>Hasta<input type="date" value={end} onChange={e=>setEnd(e.target.value)}/></label>
    <label>Resolución
     <select value={resolution} onChange={e=>setResolution(e.target.value)}>
      <option value="1min">1 minuto</option>
      <option value="5min">5 minutos</option>
      <option value="1h">1 hora</option>
      <option value="raw">Original (10 s)</option>
     </select>
    </label>
    <button className="refresh" onClick={refresh}><RefreshCw size={14}/> Actualizar</button>
   </section>

   {loading?
    <div className="loading">Procesando indicadores…</div>
   :
    <>
     <div className="sectionhead">
      <div>
       <span className="eyebrow">EXECUTIVE OVERVIEW</span>
       <h2>Resumen del período</h2>
      </div>
      <span className="muted">{summary.period_start?.slice(0,10)} — {summary.period_end?.slice(0,10)}</span>
     </div>

     <section className="kpis">
      <Kpi label="Promedio visible" value={n(summary.mean)} sub="Observaciones disponibles" icon={<Activity/>}/>
      <Kpi label="Máximo registrado" value={n(summary.max)} sub={summary.max_timestamp?.slice(0,16)||'—'} icon={<TrendingUp/>} positive/>
      <Kpi label="Mínimo registrado" value={n(summary.min)} sub={summary.min_timestamp?.slice(0,16)||'—'} icon={<TrendingDown/>} warn/>
      <Kpi label="Variación del rango" value={summary.change_pct==null?'N/D':summary.change_pct.toFixed(2)+'%'} sub="Primer vs. último registro" icon={<BarChart3/>}/>
     </section>

     <section className="kpis secondary">
      <Kpi label="Observaciones únicas" value={n(summary.count)} sub="Muestras válidas"/>
      <Kpi label="Cobertura temporal" value={(quality.temporal_coverage_pct||0).toFixed(1)+'%'} sub={`${n(quality.missing_expected_timestamps)} timestamps faltantes`}/>
      <Kpi label="Anomalías" value={n(quality.anomalies_detected)} sub="Cambios abruptos detectados"/>
      <Kpi label="Archivos procesados" value={n(quality.files_total)} sub="CSV originales"/>
     </section>

     <div className="grid2">
      <section className="panel chartpanel">
       <div className="panelhead">
        <div>
         <h3>Availability over time</h3>
         <p>Serie agregada · promedio por intervalo</p>
        </div>
        <span className="legend"><i/> Tiendas visibles</span>
       </div>
       <div className="chart">
        <ResponsiveContainer width="100%" height="100%">
         <AreaChart data={series}>
          <defs>
           <linearGradient id="orangeFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#ff5a1f" stopOpacity={.28}/>
            <stop offset="95%" stopColor="#ff5a1f" stopOpacity={0}/>
           </linearGradient>
          </defs>
          <CartesianGrid stroke="#292c33" strokeDasharray="3 3"/>
          <XAxis dataKey="timestamp" tickFormatter={fmtTime} minTickGap={35} stroke="#777"/>
          <YAxis tickFormatter={v=>(v/1e6).toFixed(1)+'M'} stroke="#777"/>
          <Tooltip
           labelFormatter={(label)=>fmtTime(String(label??''))}
           formatter={(v:any)=>n(v)}
          />
          <Area type="monotone" dataKey="value" stroke="#ff6b35" strokeWidth={2} fill="url(#orangeFill)" connectNulls={false}/>
         </AreaChart>
        </ResponsiveContainer>
       </div>
      </section>

      <section className="panel">
       <div className="panelhead">
        <div><h3>Daily comparison</h3><p>Promedio observado por día</p></div>
       </div>
       <div className="chart">
        <ResponsiveContainer width="100%" height="100%">
         <BarChart data={daily}>
          <CartesianGrid stroke="#292c33" strokeDasharray="3 3"/>
          <XAxis dataKey="date" tickFormatter={v=>v.slice(5)} stroke="#777"/>
          <YAxis tickFormatter={v=>(v/1e6).toFixed(1)+'M'} stroke="#777"/>
          <Tooltip formatter={(v:any)=>n(v)}/>
          <Bar dataKey="mean" fill="#ff6b35" radius={[5,5,0,0]}/>
         </BarChart>
        </ResponsiveContainer>
       </div>
      </section>
     </div>

     <div className="grid2">
      <section className="panel">
       <div className="panelhead">
        <div><h3>Intraday profile</h3><p>Promedio por hora del día</p></div>
       </div>
       <div className="chart short">
        <ResponsiveContainer width="100%" height="100%">
         <LineChart data={hourly}>
          <CartesianGrid stroke="#292c33" strokeDasharray="3 3"/>
          <XAxis dataKey="hour" tickFormatter={v=>`${String(v).padStart(2,'0')}:00`} stroke="#777"/>
          <YAxis tickFormatter={v=>(v/1e6).toFixed(1)+'M'} stroke="#777"/>
          <Tooltip
           labelFormatter={(label)=>`${String(label??'')}:00`}
           formatter={(v:any)=>n(v)}
          />
          <Line type="monotone" dataKey="mean" stroke="#ff6b35" strokeWidth={2.5} dot={false}/>
         </LineChart>
        </ResponsiveContainer>
       </div>
      </section>

      <section className="panel insight">
       <div className="panelhead">
        <div><span className="eyebrow">CASE STUDY</span><h3>Operational insight · 10 Feb</h3></div>
        <span className="severity">HIGH IMPACT</span>
       </div>
       <div className="incident-number">−{Math.abs(incident.drop_pct||0).toFixed(1)}<small>%</small></div>
       <p>Descenso desde {n(incident.baseline_value)} hasta {n(incident.minimum_value)} tiendas visibles.</p>
       <div className="incidentmeta">
        <span>Inicio referencia<strong>{incident.baseline_time?.slice(11,19)}</strong></span>
        <span>Mínimo<strong>{incident.minimum_time?.slice(11,19)}</strong></span>
        <span>Recuperación 90%<strong>{incident.recovery_90pct_time?.slice(11,19)||'N/D'}</strong></span>
       </div>
       <small className="muted">Hora Colombia · sin atribución causal</small>
      </section>
     </div>

     <section className="panel events">
      <div className="panelhead">
       <div><h3>Recent anomaly signals</h3><p>Cambios abruptos según umbral MAD robusto</p></div>
       <button className="textbtn" onClick={()=>setTab('Anomaly Detection')}>Ver análisis</button>
      </div>
      <div className="tablewrap">
       <table>
        <thead><tr><th>Timestamp</th><th>Valor</th><th>Variación</th><th>Tipo</th></tr></thead>
        <tbody>
         {anomalies.slice(0,6).map((a,i)=>
          <tr key={i}>
           <td>{a.timestamp?.slice(0,19)}</td>
           <td>{n(a.value)}</td>
           <td className={a.change_pct<0?'negative':'positive'}>{a.change_pct?.toFixed(2)}%</td>
           <td><span className="pill">Cambio abrupto</span></td>
          </tr>
         )}
        </tbody>
       </table>
      </div>
     </section>

     {tab==='Data Quality'&&
      <section className="panel">
       <div className="panelhead">
        <div><h3>Data quality & coverage</h3><p>Integridad, frecuencia y trazabilidad de los CSV originales</p></div>
       </div>
       <div className="qualitygrid">
        {[
         ['Filas originales',n(quality.records_original)],
         ['Filas únicas',n(quality.records_unique)],
         ['Duplicados',n(quality.duplicate_rows)],
         ['Timestamps faltantes',n(quality.missing_expected_timestamps)],
         ['Intervalos con huecos',n(quality.gap_intervals)],
         ['Ceros conservados',n(quality.zero_values)],
         ['Conflictos',n(quality.conflicting_timestamps)],
         ['Frecuencia modal',quality.observed_frequency_mode_seconds+' s']
        ].map(([k,v])=>
         <div className="qualityitem" key={k}>
          <small>{k}</small><strong>{v}</strong>
         </div>
        )}
       </div>
       <div className="coveragebar">
        <span style={{width:`${quality.temporal_coverage_pct||0}%`}}/>
       </div>
       <p className="muted">Cobertura temporal observada: {(quality.temporal_coverage_pct||0).toFixed(2)}%. Los huecos se conservan como ausencia de observación.</p>
      </section>
     }

     {tab==='Anomaly Detection'&&
      <section className="panel">
       <div className="panelhead">
        <div><h3>Anomaly detection</h3><p>Variaciones abruptas detectadas con MAD robusto; no son causas confirmadas</p></div>
       </div>
       <div className="tablewrap">
        <table>
         <thead><tr><th>Timestamp</th><th>Valor</th><th>Valor anterior</th><th>Cambio absoluto</th><th>Variación</th></tr></thead>
         <tbody>
          {anomalies.map((a,i)=>
           <tr key={i}>
            <td>{a.timestamp?.slice(0,19)}</td>
            <td>{n(a.value)}</td>
            <td>{n(a.previous_value)}</td>
            <td>{n(a.change_abs)}</td>
            <td className={a.change_pct<0?'negative':'positive'}>{a.change_pct?.toFixed(2)}%</td>
           </tr>
          )}
         </tbody>
        </table>
       </div>
      </section>
     }

     {tab==='Availability Trends'&&
      <section className="panel">
       <div className="panelhead">
        <div><h3>Availability trends detail</h3><p>Promedio observado por día y su cobertura efectiva</p></div>
       </div>
       <div className="tablewrap">
        <table>
         <thead><tr><th>Fecha</th><th>Promedio</th><th>Mínimo</th><th>Máximo</th><th>Observaciones</th><th>Cobertura</th></tr></thead>
         <tbody>
          {daily.map((d,i)=>
           <tr key={i}>
            <td>{d.date}</td>
            <td>{n(d.mean)}</td>
            <td>{n(d.min)}</td>
            <td>{n(d.max)}</td>
            <td>{n(d.observations)}</td>
            <td>{d.coverage_pct.toFixed(2)}%</td>
           </tr>
          )}
         </tbody>
        </table>
       </div>
      </section>
     }

     <section className="panel assistant" id="assistant">
      <div className="panelhead">
       <div className="assistant-title">
        <div className="boticon"><Bot/></div>
        <div><h3>Rappi Data Assistant</h3><p>Consulta los datos con lenguaje natural · Python calcula, IA explica</p></div>
       </div>
       <span className="status"><i/> {ai}</span>
      </div>

      <div className="suggestions">
       {[
        '¿Cuál fue el promedio de tiendas visibles?',
        '¿Qué ocurrió el 10 de febrero?',
        '¿Cuáles son las principales anomalías?',
        '¿Cuál es la cobertura del dataset?'
       ].map(x=><button key={x} onClick={()=>ask(x)}>{x}</button>)}
      </div>

      <div className="chatlog">
       {messages.length===0?
        <div className="emptychat">Pregunta sobre disponibilidad, tendencias, anomalías o calidad de datos.</div>
       :
        messages.map((m,i)=>
         <div className={'bubble '+m.role} key={i}>
          <b>{m.role==='user'?'Tú':'Data Assistant'}</b>
          <p>{m.text}</p>
          {m.mode&&<small>{m.mode==='fallback'?'PYTHON FALLBACK':m.mode==='ai'?'GEMINI + PYTHON':'CONEXIÓN'}</small>}
         </div>
        )
       }
      </div>

      <form className="chatinput" onSubmit={e=>{e.preventDefault();ask()}}>
       <input value={question} onChange={e=>setQuestion(e.target.value)} placeholder="Ej. ¿En qué horario se registraron los valores más altos?"/>
       <button disabled={chatBusy||!question.trim()}>{chatBusy?'Consultando…':'Enviar'}</button>
      </form>
     </section>

     <footer>
      RAPPI STORE INTELLIGENCE
      <span>Fuente: synthetic_monitoring_visible_stores · America/Bogota · {n(quality.records_unique)} observaciones únicas</span>
     </footer>
    </>
   }
  </main>
 </div>;
}

function Kpi({label,value,sub,icon,positive,warn}:any){
 return <div className="kpi">
  <div className="kpitop">
   <span>{label}</span>
   <div className={'kpiicon '+(positive?'green':warn?'red':'')}>
    {icon||<Activity size={17}/>}
   </div>
  </div>
  <strong>{value}</strong>
  <small>{sub}</small>
 </div>;
}
