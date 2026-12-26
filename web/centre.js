// Only Python-computed estimates are shown. Filtering never changes an input.
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=p=>p==null?'—':(100*p).toFixed(1)+'%';
const signed=n=>n==null?'—':(n>0?'+':'')+n.toFixed(1);
function markUnavailable(select,value,label=value){
  const unavailable=new Option(label,value,true,true);
  unavailable.disabled=true;
  select.prepend(unavailable);
}
const option=(value,label)=>`<option value="${esc(value)}">${esc(label)}</option>`;
const utc=stamp=>stamp.slice(0,10);
const final=g=>g.home_score!=null;
const teamProbability=g=>(final(g)||g.issued_at)?g.p:null;
const pending=g=>!final(g)&&Date.parse(g.utc)>Date.now();
const pageSize=20;
const dates=new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',timeZone:'UTC'});
const dateLabel=g=>dates.format(new Date(g.utc));
const name=(data,g,side)=>esc(data.teams[g[side]]);
const form=s=>s.form?Array.from(s.form,v=>`<span class="mc-form" data-result="${v}">${v}</span>`).join(''):'—';

function matchCard(data,g,active){
  const p=teamProbability(g);
  return `<li><button type="button" data-match="${g.id}" aria-pressed="${active}" aria-controls="mc-detail">
    <span class="mc-event">${esc(g.competition==='NCAA tournament'?g.headline.split(' - ').at(-1)||g.competition:g.competition)}</span>
    <span class="mc-pair"><span class="mc-time">${dateLabel(g)}<small>${final(g)?'Final':pending(g)?g.utc.slice(11,16):'No result'}</small></span>
    <span class="mc-team">${['home','away'].map((side,i)=>`<span><span>${name(data,g,side)}</span><b>${final(g)?g[side+'_score']:pct(p==null?null:i?1-p:p)}</b></span>`).join('')}</span>
    <span aria-hidden="true">›</span></span></button></li>`;
}

function odds(label,p){
  return `<div class="mc-odds"><div><b>${pct(p)}</b><span>${label}</span><b>${pct(p==null?null:1-p)}</b></div>
    ${p==null?'':`<div class="mc-bar" aria-hidden="true"><i style="width:${100*p}%"></i></div>`}</div>`;
}

function forecastNote(g,trained){
  if(teamProbability(g)==null){
    if(!final(g))return 'No saved pre-tip estimate is available for this game.';
    return trained?'Each team needs five earlier box scores and complete inputs.':'First training season. No earlier model available.';
  }
  return `Trained through ${trained}. ${final(g)?'Retrospective estimate for the actual matchup.':'Scheduled in this snapshot. Results and changes after the snapshot are unavailable.'}`;
}

function gameRecord(data,g){
  const record=data.game_records?.[g.id];
  if(!record||!final(g)||g.competition!=='NCAA tournament')return '';
  const {venue,local_date:localDate,box_score:box,checked_utc:checked}=record;
  const day=dates.format(new Date(localDate+'T00:00:00Z'));
  return `<section class="mc-record" aria-label="Postgame record">
    <div class="mc-site"><strong>${esc(venue.name)}</strong>
      <span>${esc(venue.city)}, ${esc(venue.state)} · <time datetime="${esc(localDate)}">${esc(day)}</time> local</span></div>
    <p>Starting lineups and coaches unavailable in this view.</p>
    <p><a href="${esc(box)}">Official box score</a> · Checked ${esc(checked.slice(0,10))} UTC</p>
    <p>Postgame information excluded from predictions.</p></section>`;
}

function detail(data,g){
  const [a,b]=g.stats;
  const p=teamProbability(g);
  const row=(label,show)=>`<div class="mc-stat"><b>${show(a)}</b><span>${label}</span><b>${show(b)}</b></div>`;
  const side=(key,s,i)=>`<div class="mc-side"><small>${g.seeds?'Seed '+g.seeds[i]:g.neutral?'Neutral site':i?'Away':'Home'}</small>
    <strong>${name(data,g,key)}</strong><div role="group" aria-label="Last five, oldest first">${form(s)}</div></div>`;
  const trained=data.model.train_years.at(-1);
  const weights=(p==null?[]:g.impact??[]).map((value,i)=>({value,label:data.features[i]})).filter(x=>x.value!==0)
    .sort((a,b)=>Math.abs(b.value)-Math.abs(a.value));
  return `<div class="mc-detail-top"><span class="eyebrow">${esc(g.competition)}</span><button id="mc-back" type="button">Game list ↑</button></div>
    <p class="mc-date">${esc(g.utc.replace('T',' ').replace('Z',' UTC'))}${g.neutral?' · Neutral site':''}</p>
    ${g.headline&&g.headline!==g.competition?`<p class="mc-caption">${esc(g.headline)}</p>`:''}
    <div class="mc-duel">${side('home',a,0)}<div class="mc-final"><strong>${final(g)?g.home_score+' – '+g.away_score:'vs'}</strong><small>${final(g)?'Final':pending(g)?'Scheduled':'No result'}</small></div>${side('away',b,1)}</div>
    ${gameRecord(data,g)}
    <h3>${final(g)?'Pregame replay':'Win probability'}</h3>
    ${!final(g)||g.seed_p==null?'':odds('Seed baseline · primary',g.seed_p)}
    ${odds('Team stats · experiment',p)}
    <p class="mc-caption">${forecastNote(g,trained)}</p>
    ${g.issued_at?`<p class="mc-caption">Estimate generated <time datetime="${esc(g.issued_at)}">${esc(g.issued_at.slice(0,16).replace('T',' '))} UTC</time>. Publication unverified.</p>`:''}
    ${g.archive?`<a class="mc-link" href="#matchup?compare_year=${data.season}&compare_game=${encodeURIComponent(g.archive)}">Compare tournament models →</a>`:''}
    ${weights.length?`<details class="mc-explain"><summary>Why these probabilities?</summary>
      ${g.seed_p==null?'':'<p>The primary model uses the difference in seeds. Equal seeds have equal odds.</p>'}
      <p>Each bar points toward the team it favors. Values show how much each factor shifts the model’s log odds.</p>
      ${weights.map(w=>`<div class="mc-effect"><span>${esc(w.label)}</span><span class="mc-meter" aria-hidden="true"><i class="${w.value>0?'left':'right'}" style="width:${50*Math.abs(w.value/weights[0].value)}%"></i></span><span>${name(data,g,w.value>0?'home':'away')} · ${(w.value>0?'+':'')+w.value.toFixed(3)}</span></div>`).join('')}
      <p>Positive values favor the left team, negative values favor the right. Their sum gives the left team’s log odds. This model uses no seeds, injuries or lineups.</p></details>`:''}
    <h3>Before tip-off</h3>
    <p class="mc-caption">Games before ${g.before} UTC · last five shown oldest first.${g.competition==='NCAA tournament'?' Inputs frozen before the NCAA tournament.':''}</p>
    <div class="mc-stats">${row('Record',s=>s.games?`${s.wins}–${s.games-s.wins}`:'—')}
    ${row('Last five margin',s=>signed(s.recent))}${row('Net pts / 100',s=>signed(s.net))}
    ${row('Opponent net / 100',s=>signed(s.strength))}${row('Turnover rate',s=>pct(s.turns))}
    ${row('Rebound share',s=>pct(s.boards))}${row('Three-point shooting',s=>pct(s.three))}
    ${row('Box scores',s=>s.boxes+' / '+s.games)}</div>
    <p class="mc-caption">Per 100 estimated possessions. Opponent net is the average efficiency margin of previous opponents. Records use covered games only.</p>
    ${g.competition==='NIT'?`<a class="mc-link" href="#centre?year=${data.season}&event=NIT&tab=table">View ${data.season} NIT records →</a>`:
      `<a class="mc-link" href="#record?season=${data.model.ncaa?data.season:'all'}">NCAA tournament track record · ${data.model.ncaa?data.season:'all holdout years'} →</a>`}`;
}

function standings(data,games){
  const records=new Map();
  for(const g of games.filter(final)){
    for(const [side,other] of [['home','away'],['away','home']]){
      const id=g[side],t=records.get(id)??{id,w:0,l:0,diff:0};
      const d=g[side+'_score']-g[other+'_score'];
      t.diff+=d;t[d>0?'w':'l']++;records.set(id,t);
    }
  }
  const rate=t=>t.w/(t.w+t.l);
  const sorted=[...records.values()].sort((a,b)=>rate(b)-rate(a)||b.w-a.w||data.teams[a.id].localeCompare(data.teams[b.id]));
  return `<p class="mc-caption">Finals in this selection, sorted by win rate. These are covered results only. Official standings and tiebreakers may differ.</p>
    ${!sorted.length?'<p>No finals in this selection.</p>':`<table><thead><tr><th>Team</th><th>W</th><th>L</th><th>Win %</th><th>+/−</th></tr></thead><tbody>
    ${sorted.map(t=>`<tr><td>${esc(data.teams[t.id])}</td><td>${t.w}</td><td>${t.l}</td><td>${pct(rate(t))}</td><td>${t.diff>0?'+':''}${t.diff}</td></tr>`).join('')}</tbody></table>`}`;
}

function audit(data,summary){
  const r=summary.centre.ncaa, season=data.model.ncaa, replay=data.model.replay;
  const saved=data.games.filter(g=>!final(g)&&teamProbability(g)!=null).length;
  const result=(label,n,d)=>`<div class="mc-audit-line"><span>${label}</span><b>${n} / ${d}</b><strong>${pct(n/d)}</strong></div>`;
  return `<section class="mc-audit"><h2>March Madness backtest</h2><p class="mc-caption">${summary.centre.holdout.join('–')} · identical played main-bracket games · one point per correct winner</p>
    ${result('Seed baseline',r.seed.correct,r.seed.n)}${result('Team stats experiment',r.form.correct,r.form.n)}
    <p>For known matchups, the seed model scored ${r.seed.brier.toFixed(5)} Brier versus ${r.form.brier.toFixed(5)} for team stats. Lower is better. The seed baseline stays primary. Exact 50–50 seed ties use bracket order, which can differ from the game list.</p>
    <details class="mc-explain"><summary>Probability scores and uncertainty</summary>
    <p>Log loss was ${r.seed.log_loss.toFixed(5)} for seeds and ${r.form.log_loss.toFixed(5)} for team stats. The Brier gap (team stats minus seeds) was ${r.uncertainty.brier_gap.toFixed(5)}. The 95% interval runs from ${r.uncertainty.interval95[0].toFixed(5)} to ${r.uncertainty.interval95[1].toFixed(5)} using 5,000 resamples of only ${r.uncertainty.tournaments} tournaments. These estimates are unstable.</p></details>
    ${result('Seed bracket replay',r.bracket_correct,r.seed.n)}
    <p>Bracket replay carries each pick forward, so early misses can cost later rounds. This reconstruction starts after the First Four, excludes no-contests and was never published before play.</p>
    ${season?`<h3>${data.season} tournament</h3>${result('Seed matchup picks',season.seed.correct,season.seed.n)}${result('Team stats matchup picks',season.form.correct,season.form.n)}${result('Seed bracket replay',season.bracket_correct,season.seed.n)}`:''}
    <h3>${data.season} · all covered competitions</h3>
    ${replay?result('Team stats replay',replay.correct,replay.n):'<p>Training season only.</p>'}
    <p>${data.model.finals} finals · ${data.model.boxes} paired box scores · ${saved} saved scheduled estimates. Historical probabilities are calculated retrospectively. No verified published record exists for this experiment.</p>
    <a href="#record?season=${season?data.season:'all'}">Inspect NCAA seed picks · ${season?data.season:'all holdout years'} →</a></section>`;
}

export async function mountCentre(container,{summary,request,params,isCurrent}){
  const years=summary.centre.years;
  let year=params.get('year')??String(years[0]), version=0, hash=location.hash;
  let competition=params.get('event')??'';
  const current=()=>isCurrent()&&container.isConnected&&location.hash===hash;
  const $=q=>container.querySelector(q);
  container.innerHTML=`<section class="mc"><header class="mc-head"><div><p class="eyebrow">Men’s Division I</p><h1>Match centre</h1></div>
    <label>Season ending<select id="mc-year">${years.map(y=>option(y,y)).join('')}</select></label></header>
    <div id="mc-season" tabindex="-1"></div></section>`;
  const select=$('#mc-year'),shell=$('#mc-season');
  function sync(values,push=false){
    if(!current())return;
    const q=new URLSearchParams({year});
    for(const [key,value] of Object.entries(values))if(value)q.set(key,value);
    const url=`#centre?${q}`;
    if(push)history.pushState(null,'',url);
    else history.replaceState(null,'',url);
    hash=location.hash;
  }
  async function load(query){
    const token=++version;
    select.value=year;
    if(!years.some(y=>String(y)===year)){
      const label=/^\d{4}$/.test(year)?year:'Invalid year';
      markUnavailable(select,year,label);
      const cancelled=summary.provenance.cancelled_years.includes(Number(label));
      const archive=summary.years.includes(Number(label));
      shell.innerHTML=`<section class="panel" role="status"><h2>${label}${competition&&competition!=='all'?' · '+esc(competition):''} · schedule unavailable</h2>
        <p>No competition schedule is bundled for this season.${cancelled?' The NCAA tournament was cancelled.':''}</p>
        <a href="#archive${archive?'?year='+year:''}">${archive?'Open '+year+' NCAA bracket':'Browse historical NCAA brackets'} →</a></section>`;
      return;
    }
    const retry=document.activeElement===$('#mc-retry');
    if(retry)shell.focus({preventScroll:true});
    shell.innerHTML=`<div class="loading" role="status">Loading ${year} games…</div>`;
    try{
      const data=await request('/api/centre?year='+year);
      if(!current()||token!==version)return;
      if(String(data.season)!==year)throw Error('Mismatched season');
      render(data,query,token);
      if(retry&&document.activeElement===shell)select.focus({preventScroll:true});
    }catch{
      if(!current()||token!==version)return;
      shell.innerHTML=`<p role="alert">The ${year} schedule couldn’t load.</p><button id="mc-retry">Retry schedule</button>`;
      $('#mc-retry').onclick=()=>load(query);
      if(retry&&document.activeElement===shell)$('#mc-retry').focus({preventScroll:true});
    }
  }
  select.onchange=()=>{
    if(!current())return;
    year=select.value;
    const query=new URLSearchParams();
    if(competition)query.set('event',competition);
    sync(Object.fromEntries(query),true);
    load(query);
  };
  function render(data,query,token){
    const valid=()=>current()&&token===version;
    const groups=new Map();
    for(const g of data.games){
      const group=g.tournament?'Tournaments & events':g.conference?'Conferences':'Other';
      if(!groups.has(group))groups.set(group,new Set());
      groups.get(group).add(g.competition);
    }
    const options=['Tournaments & events','Conferences','Other'].map(group=>{
      if(!groups.has(group))return '';
      const names=[...groups.get(group)].sort((a,b)=>a.localeCompare(b));
      return `<optgroup label="${group}">${names.map(n=>option(n,n)).join('')}</optgroup>`;
    }).join('');
    const sites=Object.values(data.game_records??{});
    const venue=sites[0]?.venue;
    const scheduled=data.model.scheduled>0;
    const upcoming=data.games.some(pending);
    shell.innerHTML=`<div class="mc-snapshot"><span>Snapshot · ${utc(data.as_of)} UTC</span>
      ${summary.years.includes(data.season)?`<a href="#archive?year=${year}">Open ${year} NCAA bracket →</a>`:data.season===summary.field.season?`<a href="#${year}">NCAA tournament field pending →</a>`:''}</div>
      ${data.game_record_error?'<p role="status">Final Four venue records could not be verified. Scores are still available.</p>':''}
      <div class="mc-filters">
        <label>Competition<select id="mc-event"><option value="">All competitions</option>${options}</select></label>
        <label>Team<input id="mc-team" type="search" maxlength="64" placeholder="Search teams" autocomplete="off"></label>
        <label>Games<select id="mc-status"><option value="all">All games</option>${scheduled?`<option value="scheduled">Scheduled at capture</option>${upcoming?'<option value="upcoming">Upcoming</option>':''}`:''}<option value="final">Finals</option></select></label>
        <label>Date · UTC<select id="mc-day"></select></label>
      </div>
      <div class="mc-tabs" role="group" aria-label="Match centre view">
        <button data-tab="games">Games</button><button data-tab="table">Records</button><button data-tab="audit">Model results</button></div>
      <div id="mc-output"></div>
      <details class="mc-source"><summary>Coverage and data sources</summary>
        <p>Snapshot as of ${esc(data.as_of)}. Scheduled times and results can change. Coverage requires two identified conference teams and a completed game or a dated future fixture with a confirmed time. Source labels can split one event across several entries or group multiple events together.</p>
        <p>SportsDataverse hoopR-mbb-data authors / ESPN · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Adapted schedules and team box scores. Earlier tournament years remain in the <a href="#archive">NCAA bracket archive</a>.</p>
        ${venue?`<p>Venue coverage · ${sites.length} of ${data.games.filter(g=>g.competition==='NCAA tournament').length} NCAA tournament games. Other sites are unavailable. <a href="https://www.wikidata.org/w/index.php?title=${esc(venue.wikidata)}&amp;oldid=${esc(venue.revision)}">Wikidata · ${esc(venue.license)}</a> provides the stadium and city. School box scores verify the games and local dates after play.</p>`:''}
        ${Object.entries(data.sources).map(([label,s])=>`<p><a href="${esc(s.url)}">${esc(label)} source</a> · SHA-256 <code>${esc(s.sha256)}</code></p>`).join('')}</details>`;
    const event=$('#mc-event'),team=$('#mc-team'),status=$('#mc-status'),day=$('#mc-day'),output=$('#mc-output');
    const requested=data.games.find(g=>g.id===query.get('game'));
    const initial=query.get('event')??requested?.competition??(!query.has('game')&&!scheduled&&data.games.some(g=>g.competition==='NCAA tournament')?'NCAA tournament':'');
    event.value=initial==='all'?'':initial;
    competition=initial;
    const missingEvent=event.selectedIndex<0||query.get('event')==='';
    const wrongGame=query.has('game')&&(!requested||(event.value&&requested.competition!==event.value));
    if(missingEvent||wrongGame){
      if(missingEvent)markUnavailable(event,initial,initial||'Unknown competition');
      for(const input of [team,day,status])input.closest('label').remove();
      $('.mc-tabs').remove();
      const scope=missingEvent&&!initial?'Unknown competition':event.value?esc(event.value):'All competitions';
      const fieldPending=initial==='NCAA tournament'&&data.season===summary.field.season&&summary.field.status==='unknown';
      const recovery=missingEvent?'all':event.value||'all';
      output.innerHTML=`<section class="panel mc-empty" role="status">
        <h2>${year} · ${scope}</h2>
        <p>${missingEvent?fieldPending?'The NCAA tournament field is unknown. Games await the official bracket.':'No games for this competition are available in this season’s snapshot.':'Game unavailable. The requested game does not match this season and competition.'}</p>
        <button id="mc-recover">Show ${year} ${recovery==='all'?'games across all competitions':scope+' games'} →</button></section>`;
      function recover(eventName){
        if(!valid())return;
        const values={event:eventName,status:'all'};
        sync(values,true);
        render(data,new URLSearchParams(values),token);
        $('#mc-event').focus();
      }
      event.onchange=()=>recover(event.value||'all');
      $('#mc-recover').onclick=()=>recover(recovery);
      return;
    }
    team.value=(query.get('team')||'').slice(0,64);
    const requestedStatus=query.get('status')||(event.value?'all':upcoming?'upcoming':scheduled?'scheduled':'all');
    status.value=requestedStatus;
    if(requested){
      if(final(requested)&&['scheduled','upcoming'].includes(requestedStatus))status.value='final';
      else if(!final(requested)&&(requestedStatus==='final'||(requestedStatus==='upcoming'&&!pending(requested))))status.value='scheduled';
    }
    if(status.selectedIndex<0)markUnavailable(status,requestedStatus);
    let tab=['audit','table'].includes(query.get('tab'))?query.get('tab'):'games';
    let selected=query.get('game'),offset=0,filtered=[],inspect=query.get('inspect')==='1';
    function save(){
      sync({event:event.value||'all',status:status.value,team:team.value,day:day.value,tab,game:selected,inspect:inspect?'1':''});
    }
    function filter(preferredDay=''){
      const term=team.value.trim().toLowerCase();
      filtered=data.games.filter(g=>(!event.value||g.competition===event.value)&&
        (status.value==='upcoming'?pending(g):status.value==='all'||status.value===(final(g)?'final':'scheduled'))&&
        [g.home,g.away].some(id=>data.teams[id].toLowerCase().includes(term)));
      const days=[...new Set(filtered.map(g=>utc(g.utc)))];
      day.innerHTML=option('','All dates')+days.map(d=>option(d,d)).join('');
      if(preferredDay&&!days.includes(preferredDay))day.add(new Option(preferredDay,preferredDay));
      if(preferredDay)day.value=preferredDay;
      if(day.value)filtered=filtered.filter(g=>utc(g.utc)===day.value);
      if(status.value==='final'||!scheduled)filtered.reverse();
      const index=filtered.findIndex(g=>g.id===selected);
      offset=Math.max(0,Math.floor(index/pageSize)*pageSize);
      if(index<0){
        if(selected)filtered=[];
        else selected=filtered[0]?.id;
        inspect=false;
      }
      draw();
    }
    function draw(){
      if(!valid())return;
      container.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tab===tab)));
      for(const input of [team,event,day,status])input.disabled=tab==='audit';
      save();
      output.onclick=null;
      if(tab==='audit'){
        output.innerHTML=event.value==='NIT'?`<section class="mc-audit"><h2>${year} NIT model results</h2>
          <p>No separate NIT evaluation is available for this season. NCAA main-bracket scores exclude the NIT.</p>
          <a href="#centre?year=${year}&event=NIT&tab=table">View ${year} NIT records →</a></section>`:audit(data,summary);
        return;
      }
      if(!filtered.length){
        output.innerHTML=`<div class="panel"><p role="status">${year} · ${esc(event.value||'All competitions')} · No games match these filters.</p><button id="mc-reset">Show all games across all competitions</button></div>`;
        $('#mc-reset').onclick=()=>{
          if(!valid())return;
          sync({event:'all',status:'all'},true);
          event.value=competition='';status.value='all';team.value='';selected=null;filter();event.focus();
        };
        return;
      }
      if(tab==='table'){output.innerHTML=`<section class="mc-table"><h2 tabindex="-1">${year} · ${esc(event.value||'All competitions')} records</h2>${standings(data,filtered)}</section>`;return;}
      const visible=filtered.slice(offset,offset+pageSize);
      const game=visible.find(g=>g.id===selected)??visible[0];
      output.innerHTML=`<div class="mc-layout ${inspect?'inspect':''}"><section id="mc-list" aria-label="Game list">
        <div class="mc-pagination"><span role="status">${offset+1}–${offset+visible.length} of ${filtered.length}</span>
        <button id="mc-prev" aria-label="Previous games" ${offset===0?'disabled':''}>←</button>
        <button id="mc-next" aria-label="Next games" ${offset+pageSize>=filtered.length?'disabled':''}>→</button></div>
        ${visible.some(g=>!final(g))?'<p class="mc-list-note">Experimental win chances · UTC</p>':''}
        <ol>${visible.map(g=>matchCard(data,g,g===game)).join('')}</ol></section>
        <section id="mc-detail" aria-label="Game details" tabindex="-1">${detail(data,game)}</section></div>`;
      const show=g=>{
        selected=g.id;inspect=true;$('.mc-layout').classList.add('inspect');save();
        for(const b of output.querySelectorAll('[data-match]'))b.setAttribute('aria-pressed',String(b.dataset.match===selected));
        const card=$('#mc-detail');card.innerHTML=detail(data,g);
        card.focus({preventScroll:true});
        if(matchMedia('(max-width:1000px)').matches)card.scrollIntoView({block:'start'});
      };
      output.onclick=e=>{
        if(!valid()||tab!=='games')return;
        const b=e.target.closest('button');if(!b)return;
        if(b.id==='mc-back'){inspect=false;$('.mc-layout').classList.remove('inspect');save();
          const active=$('[data-match][aria-pressed="true"]');
          active.focus({preventScroll:true});active.scrollIntoView({block:'center'});return;}
        if(b.dataset.match)show(visible.find(g=>g.id===b.dataset.match));
        else if(b.id==='mc-next'||b.id==='mc-prev'){
          offset+=b.id==='mc-next'?pageSize:-pageSize;
          selected=filtered[offset].id;draw();
          $('[data-match]').focus();
        }
      };
    }
    event.onchange=()=>{
      if(!valid())return;
      competition=event.value||'all';
      sync({event:competition},true);
      selected=null;inspect=false;
      if(event.value)status.value=tab==='table'?'final':'all';
      filter();
    };
    team.oninput=()=>{if(valid()){selected=null;filter(day.value);}};
    status.onchange=()=>{if(valid()){selected=null;filter();}};
    day.onchange=()=>{if(valid()){selected=null;filter(day.value);}};
    container.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{
      if(!valid())return;
      tab=b.dataset.tab;
      if(tab==='table'&&['scheduled','upcoming'].includes(status.value)){status.value='final';selected=null;filter();}
      else draw();
    });
    filter(requested&&query.has('day')?utc(requested.utc):query.get('day'));
    const destination=tab==='table'?$('.mc-table h2'):inspect&&tab==='games'?$('#mc-detail'):null;
    if(destination&&(document.activeElement===document.body||document.activeElement?.closest('nav'))){
      destination.focus({preventScroll:true});
      destination.scrollIntoView({block:'start'});
    }
  }
  await load(params);
}
