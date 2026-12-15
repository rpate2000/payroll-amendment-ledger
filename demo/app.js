const $=id=>document.getElementById(id), ids=['region','start','end','cutoff','trigger','lens'];
const fmt=n=>new Intl.NumberFormat('en-US').format(n), amount=n=>(n/1e8).toFixed(2)+'M units';
let before, current, liveRows;
function get(){return Object.fromEntries(ids.map(k=>[k,k==='lens'?$(k).value:Number($(k).value)]));}
function point(s,day){
 const sums=[0,0,0];
 for(let r=0;r<4;r++){if(s.region!==-1&&s.region!==r)continue;
 for(let p=s.start-1;p<s.end;p++)DATA[r][day][p].forEach((v,k)=>sums[k]+=v);}
 return {day, observed:sums[0], signed:sums[1], gross:sums[2], review:sums[2]>Math.round(s.trigger*1e8)};
}
function draw(why){
 const s=get();
 if(!$('scope').checkValidity()||s.start>s.end){$('basis').textContent='Enter a valid cycle range and select a cutoff. The chart still shows the last valid selection.';return;}
 const q=point(s,s.cutoff), b=point(s,7), first=!before||why==='reset', labels={region:'Region',start:'First cycle',end:'Last cycle',cutoff:'Cutoff day',trigger:'Review threshold',lens:'Chart lens'};
 const scope=[s.region===-1?'All regions':'Region '+s.region,'Cycles '+s.start+'–'+s.end].join(' · ');
 const category=['region','start','end'].includes(why)?'Scope':why==='lens'?'View':'Scenario';
 $('basis').textContent=(first?(why==='reset'?'Reset to default · ':'Default scenario · '):category+' changed: '+labels[why]+' · ')+scope+' · cutoff day '+s.cutoff+'. Day 7 fixed benchmark: '+amount(b.gross)+'.';
 $('metrics').innerHTML=[['Gross exposure','gross'],['Signed final minus observed','signed']].map(([label,k])=>'<div>'+label+'<strong>'+(first?'':amount(before[k])+' → ')+amount(q[k])+'</strong></div>').join('');
 const t=$('stamp');t.textContent=q.review?'REVIEW':'BELOW TRIGGER';t.classList.toggle('clear',!q.review);
 $('legend').textContent=s.lens==='gross'?'Bars show gross exposure; dashed line shows the review trigger.':'Bars show signed net; the stamp and table still use gross exposure.';
 const days=[...new Set([0,7,10,12,15,18,21,24,s.cutoff])].sort((a,b)=>a-b);
 liveRows=days.map(d=>point(s,d));current=s;before=q;
 const versus=s.lens==='signed', vals=liveRows.map(a=>a[s.lens]), trigger=Math.round(s.trigger*1e8);
 const low=versus?Math.min(0,...vals):0, high=Math.max(1,...vals,versus?0:trigger);
 const y=n=>164-128*(n-low)/(high-low), x=i=>38+i*(510/liveRows.length);
 const base=y(0);
 $('plot').innerHTML='<svg viewBox="0 0 590 206" role="img" aria-label="Checkpoint '+s.lens+' exposure; exact values in table"><line x1="30" y1="'+base+'" x2="572" y2="'+base+'" stroke="#7895a1"/>'+(!versus?'<line x1="30" y1="'+y(trigger)+'" x2="572" y2="'+y(trigger)+'" stroke="#f0b291" stroke-width="2" stroke-dasharray="6 4"/>':'')+liveRows.map((r,i)=>{
 const v=r[s.lens], top=Math.min(y(v),base), h=Math.max(2,Math.abs(y(v)-base));
 return '<rect x="'+x(i)+'" y="'+top+'" width="36" height="'+h+'" fill="'+(r.day===s.cutoff?'#dfef8f':v<0?'#f0b291':'#7098a9')+'"><title>Day '+r.day+': '+fmt(v)+' cents</title></rect><text x="'+(x(i)+18)+'" y="189" text-anchor="middle" font-size="20">'+r.day+'</text>';}).join('')+'</svg>';
 $('rows').innerHTML=liveRows.map(r=>'<tr><td>'+r.day+'</td><td>'+fmt(r.gross)+'</td><td>'+fmt(r.signed)+'</td><td>'+(r.review?'Yes':'No')+'</td></tr>').join('');
}
ids.forEach(id=>$(id).addEventListener('input',()=>draw(id)));
$('scope').addEventListener('submit',event=>event.preventDefault());$('scope').addEventListener('reset',()=>setTimeout(()=>draw('reset'),0));
$('export').onclick=()=>{const csv=['cutoff_day,gross_cents,signed_cents,review,region,first_cycle,last_cycle,trigger_cents',...liveRows.map(r=>[r.day,r.gross,r.signed,r.review,current.region,current.start,current.end,Math.round(current.trigger*1e8)].join(','))].join('\n')+'\n';const url=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));const a=document.createElement('a');a.href=url;a.download='payroll-checkpoints.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
draw('initial');
