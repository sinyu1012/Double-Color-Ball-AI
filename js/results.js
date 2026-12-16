// Only server-verified, already drawn records enter this view.
const PerformanceBoard = (() => {
    const el = id => document.getElementById('track' + id);
    const cash = n => n === null ? '待核' : (n > 0 ? '+' : '') + n.toLocaleString('zh-CN') + ' 元';
    const pct = n => n === null ? '待核' : (n * 100).toFixed(1) + '%';
    const cohort = r => Object.keys(r.entrants).sort().join('|');
    const tier = n => n ? '一二三四五六'[n-1] + '等奖' : '未中';
    let chart;

    function account(records, id) {
        let paid = 0, reds = 0, blues = 0, wins = 0, streak = 0, longest = 0, best = 7;
        const bills = [];
        for (const r of records) {
            const m = r.entrants[id];
            if (!m) continue;
            paid = paid === null || m.paid === null ? null : paid + m.paid;
            reds += m.reds;
            blues += m.blues;
            wins += m.tiers.length;
            best = Math.min(best, ...m.tiers);
            streak = m.tiers.length ? 0 : streak+1;
            longest = Math.max(streak, longest);
            bills.push({period:r.period, paid:m.paid, best:m.tiers.length ? Math.min(...m.tiers) : 0,
                net:paid === null ? null : paid-10*(bills.length+1)});
        }
        const count = bills.length, cost = count*10, net = bills.at(-1)?.net ?? null;
        return {id, count, cost, paid, net, roi:net === null ? null : net/cost, best:best===7 ? 0 : best,
            red:reds/(count*5), blue:blues/(count*5), wins, longest, bills};
    }

    function row(parent, values) {
        const tr = parent.insertRow();
        for (const value of values) {
            const cell = tr.insertCell();
            if (value instanceof Node) cell.append(value);
            else cell.textContent = value;
        }
        return tr;
    }

    function plot(records, a) {
        const shared = records.filter(r => r.entrants[a.id] && r.entrants.random);
        const ref = account(shared, 'random'), paired = account(shared, a.id);
        const same = a.id !== 'random' && shared.length && a.net !== null && ref.net !== null;
        el('Compare').textContent = a.id === 'random' ? '随机基准采用开奖前已登记的随机组合。' :
            same ? '与随机基准共同参赛 ' + shared.length + ' 期，模拟净额差 ' + cash(paired.net-ref.net) :
            '没有可结算的同期随机基准，不用事后随机数补齐。';
        chart?.destroy();
        const canvas = el('Chart');
        canvas.parentElement.hidden = a.net === null;
        if (canvas.parentElement.hidden) return;
        const sets = [{label:'累计净额',data:[0,...a.bills.map(b => b.net)],
            borderColor:'#2563eb', backgroundColor:'rgba(37,99,235,.09)',fill:'origin'}];
        if (same && shared.length === a.count) sets.push({label:'同期随机',data:[0,...ref.bills.map(b=>b.net)],
            borderColor:'#b7791f',borderDash:[5,4]});
        if (typeof Chart === 'undefined') {
            const ctx = canvas.getContext('2d');
            canvas.width = 720;
            canvas.height = 310;
            canvas.style.width = '100%';
            canvas.style.height = '100%';
            const values = sets.flatMap(s => s.data);
            const lo = Math.min(...values), hi = Math.max(...values);
            const y = n => 260 - 215*(n-lo)/(hi-lo || 1);
            ctx.font = '22px sans-serif';
            for (const n of new Set([lo,0,hi])) {
                ctx.fillStyle = '#52657e';
                ctx.fillText('¥'+n,0,y(n)+6,98);
                ctx.fillStyle = '#dbe4f0';
                ctx.fillRect(105,y(n),600,2);
            }
            for (const line of sets) {
                ctx.beginPath();
                ctx.strokeStyle = line.borderColor;
                ctx.lineWidth = 4;
                ctx.setLineDash(line.borderDash || []);
                line.data.forEach((n,i) => ctx.lineTo(105+600*i/a.count,y(n)));
                ctx.stroke();
            }
            ctx.fillStyle='#52657e';
            ctx.fillText('起点',105,296);
            ctx.fillText(a.bills.at(-1).period+' 期',605,296);
            if (sets.length>1) ctx.fillText('虚线为同期随机',260,296);
            return;
        }
        chart = new Chart(canvas, {type:'line',data:{labels:['起点',...a.bills.map(b => b.period)],datasets:sets},
            options:{responsive:true,maintainAspectRatio:false,animation:false,interaction:{mode:'index',intersect:false},
                elements:{point:{radius:a.count>20?1:3,hoverRadius:5},line:{borderWidth:2}},
                scales:{x:{grid:{display:false},ticks:{maxTicksLimit:6,maxRotation:0}},
                    y:{beginAtZero:true,ticks:{callback:n=>'¥'+n}}},
                plugins:{legend:{display:sets.length>1},tooltip:{callbacks:{label:c=>c.dataset.label+' '+cash(c.parsed.y)}}}}});
    }

    function mount(data) {
        const names = new Map(), cohorts = new Map();
        for (const r of data.records) {
            for (const [id, m] of Object.entries(r.entrants)) names.set(id,m.name);
            const key = cohort(r);
            if (!cohorts.has(key)) cohorts.set(key,[]);
            cohorts.get(key).push(r.period);
        }
        for (const [key, periods] of [...cohorts].reverse()) {
            el('Cohort').add(new Option('同阵容 '+periods[0]+'–'+periods.at(-1)+' · '+periods.length+' 期',key));
        }
        function render() {
            const id = el('Model').value;
            const records = data.records.filter(r => !el('Cohort').value || cohort(r)===el('Cohort').value)
                .slice(-Number(el('Range').value));
            el('Body').hidden = !records.length;
            if (!records.length) {
                el('Status').textContent='暂时没有可核验的实测记录。';
                return;
            }
            const metric = el('Sort').value;
            const list = [...names.keys()].map(k => account(records,k)).filter(a=>a.count)
                .sort((a,b)=>Number(a.count<5)-Number(b.count<5) ||
                    ((b[metric]??-Infinity)-(a[metric]??-Infinity)) || b.count-a.count);
            el('Status').textContent = records[0].period+' — '+records.at(-1).period+' · '+records.length+
                ' 期实测 · '+list.length+' 个参赛方'+(new Set(records.map(cohort)).size>1?' · 可筛选同阵容':' · 同期对比')+
                (list.some(a=>a.count<5)?' · 不满 5 期单列在后':'');
            el('Rows').replaceChildren();
            el('Model').replaceChildren();
            for (const a of list) {
                const label = names.get(a.id);
                el('Model').add(new Option(label,a.id));
                const button = document.createElement('button');
                button.textContent=label+(a.count<5?' *':'');
                button.onclick=()=>{el('Model').value=a.id; select();};
                const tr = row(el('Rows'),[button,a.count,a.red.toFixed(2),pct(a.blue),a.wins,cash(a.net),pct(a.roi)]);
                tr.dataset.key=a.id;
            }
            el('Model').value=list.some(a=>a.id===id) ? id : list.reduce((a,b)=>a.count>=b.count?a:b).id;
            function select() {
                const a=list.find(x=>x.id===el('Model').value);
                for (const tr of el('Rows').rows) {
                    const chosen=tr.dataset.key===a.id;
                    tr.classList.toggle('chosen',chosen);
                    tr.querySelector('button').setAttribute('aria-pressed', String(chosen));
                }
                el('Stats').replaceChildren();
                for (const [name,value] of [['模拟投入',a.cost+' 元'],['常规奖金',a.paid===null?'待核':a.paid+' 元'],
                                            ['累计净额',cash(a.net)],['模拟回报率',pct(a.roi)]]) {
                    const box=document.createElement('div'), strong=document.createElement('strong');
                    strong.textContent=value;
                    box.append(name,strong);
                    el('Stats').append(box);
                }
                el('Note').textContent = names.get(a.id)+' · '+a.count+' 期 / '+5*a.count+' 组 · '+(a.best?'最高'+tier(a.best):'未中常规奖')+
                    ' · 最长连续未中 '+a.longest+' 个参赛期'+(a.net===null?' · 有奖金待核，暂停绘制累计曲线':'');
                el('Bill').replaceChildren();
                for (const b of [...a.bills].reverse()) {
                    const link=document.createElement('a');
                    link.href='/draws/20'+b.period+'/';
                    link.textContent=b.period;
                    row(el('Bill'),[link,tier(b.best),'10 元',b.paid===null?'待核':b.paid+' 元',
                        cash(b.paid===null?null:b.paid-10),cash(b.net)]);
                }
                plot(records,a);
            }
            el('Model').onchange=select;
            select();
        }
        for (const id of ['Range','Sort','Cohort']) el(id).onchange=render;
        render();
    }
    return {mount,account};
})();

function loadPerformanceBoard() {
    return fetch('/draws/results.json',{cache:'no-cache'}).then(r=>{
        if (!r.ok) throw Error('results unavailable');
        return r.json();
    }).then(PerformanceBoard.mount).catch(()=>{
        document.getElementById('trackStatus').textContent='实测榜加载失败，可先查看历期开奖与实测。';
    });
}
